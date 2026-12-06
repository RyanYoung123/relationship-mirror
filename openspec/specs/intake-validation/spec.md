# intake-validation Specification

## Purpose
在分析开始之前，把用户对关系的叙述拆成可被第三方观察的事实与用户自己的解读，并在提交前拦住推断性叙述与空事实输入，确保后续每个判断都有据可依。

## Requirements

### Requirement: 双字段分离输入

系统 SHALL 提供两个独立输入字段：「发生了什么」只接受可被第三方观察到的行为、语言、时间与场景；「我当时怎么想的」接受用户的解读、情绪与推断。字段 SHALL 分开并通过细微边框、标题标记区分：事实框稍硬朗，想法框稍柔和。占位文案 SHALL 分别为「只写你看到的、听到的。比如：对方3小时没回消息。」与「写下你当时的感受和猜测。比如：我觉得他不在乎我。」每个字段右下角 SHALL 显示极淡的当前字数/总字数，接近上限时提示「请尽量简短」。

#### Scenario: 事实与想法占位文案

- **GIVEN** 用户进入输入页
- **WHEN** 渲染两个输入框
- **THEN** 事实框的 placeholder SHALL 为「只写你看到的、听到的。比如：对方3小时没回消息。」
- **AND** 想法框的 placeholder SHALL 为「写下你当时的感受和猜测。比如：我觉得他不在乎我。」

#### Scenario: 两个字段的视觉区隔

- **GIVEN** 两个输入框同时显示
- **WHEN** 比较它们的边框、背景或标题标记
- **THEN** 事实框与想法框 SHALL 存在至少一种可辨识但不喧宾夺主的视觉差异
- **AND** 该差异 MUST NOT 仅靠颜色表达字段语义，标签文字仍需清晰可辨

#### Scenario: 字段字数反馈

- **GIVEN** 字段为空或已填写内容
- **WHEN** 用户输入文字
- **THEN** 右下角 SHALL 实时更新字数计数
- **AND** 计数 SHALL 使用低对比的等宽数字，不遮挡文本
- **AND** 接近字段上限时 SHALL 显示「请尽量简短」
- **AND** 输入超过上限时仍遵循既有 `2000` 字符限制

#### Scenario: 合法输入通过

- **GIVEN** 用户在「发生了什么」中填写「我发了三条消息，对方 6 小时没有回复」，在「我当时怎么想的」中填写「我觉得他不在乎我」
- **WHEN** 用户提交
- **THEN** 系统 SHALL 接受输入并进入事实提取阶段

#### Scenario: 事实字段中出现推断语言

- **GIVEN** 用户在「发生了什么」字段中输入「他故意不理我」
- **WHEN** 用户点击提交
- **THEN** 系统 SHALL 在进入分析流水线前提示：「‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）」
- **AND** 用户修正该字段后才 SHALL 允许进入分析流水线

### Requirement: 事实字段非空门槛

当「发生了什么」字段为空或只有空白字符时，系统 SHALL 不进入事实提取阶段，并 SHALL 返回固定提示：「请至少描述一个对方的具体行为或语言，否则分析将没有依据。」

#### Scenario: 只填写了解读字段

- **GIVEN** 用户只填写了「我当时怎么想的」，事实字段为空
- **WHEN** 系统检测到事实字段为空
- **THEN** 系统 SHALL 不调用任何分析 Prompt
- **AND** 返回上述固定提示

### Requirement: 解读字段不得充当事实来源

「我当时怎么想的」中的内容 SHALL 只作为解读阶段的上下文传入，MUST NOT 作为事实提取阶段的输入证据，也 MUST NOT 被赋予证据 ID。

#### Scenario: 解读内容不进入事实层

- **GIVEN** 用户在解读字段中写「他故意冷落我，从来不在乎我」
- **WHEN** 事实提取阶段运行
- **THEN** 事实层 MUST NOT 出现「故意」「从来不在乎」等来自解读字段的表述
- **AND** 事实层只包含事实字段中可观察的行为、语言、时间与场景

### Requirement: 关系上下文澄清

系统 SHALL 在进入三次 LLM 分析前，从 facts 与 thoughts 中识别用户与冲突对象的关系。识别 SHALL 使用「同义词 + 高置信度目标模式」：显式关系、第一人称动作/介词、判断句、同组/同部门角色优先于后文旁观的裸提及。高置信度命中时 MUST NOT 调用关系解析 LLM。无法确定、出现多个不同类型候选或仅有低置信度裸提及时，系统 SHALL 在关系解析器可用时调用一次结构化 LLM 关系解析器；输出 MUST 包含 `relationship_type`、`relationship_subject`、`evidence`、`confidence`，`evidence` MUST 能在原文中找到，低于阈值或调用失败时 SHALL 回退为 `needs_relationship`，且 MUST NOT 调用任何分析 LLM。关系选项 SHALL 包含男朋友、女朋友、伴侣、配偶、父母、子女、同事、领导、朋友、其他、不确定。

#### Scenario: 显式关系跳过提问

- **GIVEN** facts 包含「男朋友一直没有回复」
- **WHEN** 系统执行关系预检
- **THEN** 系统 MUST NOT 返回 `needs_relationship`
- **AND** 关系主体 SHALL 使用「男朋友」

#### Scenario: 同义词关系跳过提问

- **GIVEN** facts 包含「我半年前借给好朋友 5000 块钱」
- **WHEN** 系统执行关系预检
- **THEN** 系统 MUST NOT 返回 `needs_relationship`
- **AND** 关系类型 SHALL 为 `friend`
- **AND** 关系主体 SHALL 为「好朋友」

#### Scenario: 角色目标优先于旁观者

- **GIVEN** facts 包含「同组的老员工抢在我前面发言。领导听了频频点头。」
- **WHEN** 系统执行关系预检
- **THEN** 关系类型 SHALL 为 `work`
- **AND** 关系主体 SHALL 是「老员工」，MUST NOT 是后文旁观的「领导」

#### Scenario: 只有代词时提问

- **GIVEN** facts 只包含「他一直没有回复」，thoughts 也只使用「他」
- **WHEN** 系统执行关系预检
- **THEN** 系统 MUST NOT 调用任何分析 LLM
- **AND** 关系解析器可用时 MAY 先调用一次；解析失败、低置信度或证据不足时 SHALL 返回 `needs_relationship`
- **AND** 前端 SHALL 提供关系选择

#### Scenario: 低置信度输入使用 LLM 兜底

- **GIVEN** 确定性规则无法判断关系，且关系解析器已配置
- **WHEN** 系统执行关系预检
- **THEN** 系统 SHALL 最多调用一次结构化关系解析 LLM
- **AND** 当模型返回 `relationship_type=friend`、`relationship_subject=好朋友`、证据存在于 facts 且置信度达到阈值时
- **AND** 系统 SHALL 使用该关系并跳过用户提问

#### Scenario: 高置信度输入不调用 LLM

- **GIVEN** 确定性规则已命中「我借给好朋友」或「同组的老员工」
- **WHEN** 系统执行关系预检
- **THEN** 系统 MUST NOT 调用关系解析 LLM
- **AND** MUST NOT 增加额外的关系判断延迟

#### Scenario: LLM 证据不足时回退

- **GIVEN** 关系解析器返回的 `evidence` 无法在 facts 或 thoughts 中找到，或 `confidence` 低于阈值
- **WHEN** 系统校验解析结果
- **THEN** 系统 SHALL 返回 `needs_relationship`
- **AND** MUST NOT 使用该关系
- **AND** MUST NOT 调用任何分析 LLM

#### Scenario: 用户选择不确定

- **GIVEN** 系统返回 `needs_relationship`
- **WHEN** 用户选择「不确定」
- **THEN** 系统 SHALL 允许进入分析
- **AND** `relationship_type` SHALL 为 `unknown`
- **AND** 锚点检索 SHALL 被跳过

### Requirement: 其他关系的映射与校验

系统 SHALL 支持「其他」关系的具体文本输入。文本 MUST 非空、去除首尾空白，并限制为 20 个字符。系统 SHALL 先做确定性关系大类映射；未命中时 SHALL 允许用户选择关系大类。未选择大类的文本 SHALL 按 `unknown` 处理，且 MUST NOT 调用 CLI。

#### Scenario: 可映射的其他关系

- **GIVEN** 用户选择「其他」并输入「前男友」
- **WHEN** 系统执行映射
- **THEN** `relationship_type` SHALL 为 `romantic`
- **AND** `relationship_subject` SHALL 保留「前男友」

#### Scenario: 家庭类其他关系

- **GIVEN** 用户选择「其他」并输入「婆婆」
- **WHEN** 系统执行映射
- **THEN** `relationship_type` SHALL 为 `family`
- **AND** `relationship_subject` SHALL 保留「婆婆」

#### Scenario: 无法映射且未选大类

- **GIVEN** 用户输入「房东」且系统无法自动映射
- **WHEN** 用户没有选择关系大类
- **THEN** `relationship_type` SHALL 为 `unknown`
- **AND** 系统 MUST NOT 调用 CLI
- **AND** 前端 SHALL 提示补充关系大类

#### Scenario: 其他关系文本为空

- **GIVEN** 用户选择「其他」但未输入具体关系
- **WHEN** 系统校验
- **THEN** 系统 SHALL 拒绝提交
- **AND** MUST NOT 进入分析

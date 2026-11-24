# intake-validation Specification

## Purpose
在分析开始之前，把用户对关系的叙述拆成可被第三方观察的事实与用户自己的解读，并在提交前拦住推断性叙述与空事实输入，确保后续每个判断都有据可依。

## Requirements

### Requirement: 双字段分离输入

系统 SHALL 提供两个独立输入字段：「发生了什么」只接受可被第三方观察到的行为、语言、时间、场景；「我当时怎么想的」接受用户的解读、情绪与推断。两个字段 SHALL 分开填写，界面 MUST NOT 将它们合并为单一文本框。

#### Scenario: 事实字段中出现推断语言

- **GIVEN** 用户在「发生了什么」字段中输入「他故意不理我」
- **WHEN** 用户点击提交
- **THEN** 系统 SHALL 在进入分析流水线前提示：「‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）」
- **AND** 用户修正该字段后才 SHALL 允许进入分析流水线

#### Scenario: 合法输入通过

- **GIVEN** 用户在「发生了什么」中填写「我发了三条消息，对方 6 小时没有回复」，在「我当时怎么想的」中填写「我觉得他不在乎我」
- **WHEN** 用户提交
- **THEN** 系统 SHALL 接受输入并进入事实提取阶段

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

系统 SHALL 在进入三次 LLM 分析前，从 facts 与 thoughts 中检测显式关系主体。检测到「男朋友」「同事」「父母」等明确关系时，系统 SHALL 直接使用该关系；只出现「他」「她」「对方」等代词或无法确定关系时，系统 SHALL 返回 `needs_relationship`，且 MUST NOT 调用任何 LLM。关系选项 SHALL 包含男朋友、女朋友、伴侣、配偶、父母、子女、同事、领导、朋友、其他、不确定。

#### Scenario: 显式关系跳过提问

- **GIVEN** facts 包含「男朋友一直没有回复」
- **WHEN** 系统执行关系预检
- **THEN** 系统 MUST NOT 返回 `needs_relationship`
- **AND** 关系主体 SHALL 使用「男朋友」

#### Scenario: 只有代词时提问

- **GIVEN** facts 只包含「他一直没有回复」，thoughts 也只使用「他」
- **WHEN** 系统执行关系预检
- **THEN** 系统 SHALL 返回 `needs_relationship`
- **AND** MUST NOT 调用任何 LLM
- **AND** 前端 SHALL 提供关系选择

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

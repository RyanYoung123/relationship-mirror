# Spec Delta

## ADDED Requirements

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

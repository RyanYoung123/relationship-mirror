# Spec Delta

## MODIFIED Requirements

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

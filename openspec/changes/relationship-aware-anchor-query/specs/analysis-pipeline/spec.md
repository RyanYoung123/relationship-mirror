# Spec Delta

## ADDED Requirements

### Requirement: 关系上下文输入

分析请求 SHALL 接受可选的 `relationship_type` 与 `relationship_subject`。在启动三次 LLM 调用前，系统 SHALL 检查关系上下文：没有显式关系且请求未提供关系时，系统 SHALL 返回 `needs_relationship`，且 MUST NOT 调用 LLM；关系为 `unknown` 时 SHALL 正常执行三次 LLM 调用，但锚点检索 MUST 被跳过；关系已知时 SHALL 正常分析与检索。

#### Scenario: 缺少关系时不调用 LLM

- **GIVEN** 用户只写「他一直没有回复」，请求未带关系字段
- **WHEN** 调用分析接口
- **THEN** 系统 SHALL 返回 `needs_relationship`
- **AND** MUST NOT 发起任何分析 LLM 请求
- **AND** MUST NOT 消耗 CLI 配额

#### Scenario: 未知关系仍完成分析

- **GIVEN** 请求显式设置 `relationship_type=unknown`
- **WHEN** 分析执行
- **THEN** 系统 SHALL 恰好发起三次分析 LLM 请求
- **AND** 分析结果 SHALL 正常返回
- **AND** `anchor_status` SHALL 为 `needs_relationship`
- **AND** MUST NOT 调用 CLI

#### Scenario: 已知关系进入分析

- **GIVEN** 请求设置 `relationship_type=romantic` 与 `relationship_subject=男朋友`
- **WHEN** 分析执行
- **THEN** 系统 SHALL 正常执行三次 LLM 调用
- **AND** 锚点查询的 `used_keyword` SHALL 使用「男朋友」作为主体

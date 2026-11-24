# analysis-pipeline Specification

## Purpose
以三次彼此独立、串行执行的 LLM 调用，依次产出纯净的事实清单、带证据的解读视角和现实行动建议，并保证用户原始输入与分析结果不被持久化。

## Requirements

### Requirement: 三阶段独立串行调用

系统 SHALL 按「事实提取 → 解读层 → 行动层」的顺序串行执行三次独立的 LLM 调用。每次调用 MUST 使用独立 Prompt 与独立请求，MUST NOT 合并为一次对话式调用，也 MUST NOT 在三次调用之间共享对话历史；下游阶段只接收上游阶段的结构化输出。

#### Scenario: 三次调用相互独立

- **GIVEN** 一次完整分析请求通过输入校验
- **WHEN** 流水线执行
- **THEN** 系统 SHALL 发起恰好三次独立的 LLM 请求，顺序为事实提取、解读层、行动层
- **AND** 每次请求的 messages 中 MUST NOT 出现前一次调用的原始对话消息
- **AND** 事实提取阶段 MUST NOT 收到解读层或行动层的输出

### Requirement: 事实提取的纯净性

事实提取阶段的每条输出 SHALL 只描述可观察的行为、语言、时间或场景，MUST NOT 包含关于动机、性格、意图或情感状态的判断。

#### Scenario: 事实提取拒绝推断

- **GIVEN** 事实字段包含「他摔门走了」
- **WHEN** 事实提取阶段运行
- **THEN** 输出 SHALL 包含类似 `{id: "E-001", fact: "对方摔门后离开房间"}` 的条目
- **AND** 输出中 MUST NOT 出现「他很生气」「他在乎你」「他情绪失控」等任何解读性表述

### Requirement: 证据 ID

事实提取阶段 SHALL 为每条事实分配一个在当前分析内唯一的证据 ID，格式为 `E-` 加三位递增序号（如 `E-001`）。同一分析内 MUST NOT 出现重复 ID。

#### Scenario: 证据 ID 连续且唯一

- **GIVEN** 事实提取阶段产出三条事实
- **WHEN** 结果被序列化返回
- **THEN** 三条事实的 ID SHALL 为 `E-001`、`E-002`、`E-003`
- **AND** 后续解读层引用的 ID SHALL 全部存在于事实层

### Requirement: 不持久化用户输入

系统 SHALL NOT 将用户原始输入或分析结果写入数据库、对象存储或持久化日志；结果仅 SHALL 存活于当前会话，会话结束后不可恢复。

#### Scenario: 原始输入不落盘

- **GIVEN** 一次分析已完成
- **WHEN** 检查服务端日志与存储
- **THEN** 日志 SHALL 只包含调用计数、阶段状态与耗时
- **AND** MUST NOT 包含用户原始输入文本或事实/解读内容

### Requirement: 阶段失败不输出部分结果

任一阶段失败时，系统 SHALL NOT 渲染部分分析结果，SHALL 返回可重试的错误状态。

#### Scenario: 解读阶段调用失败

- **GIVEN** 事实提取成功而解读阶段调用失败
- **WHEN** 前端收到响应
- **THEN** 页面 MUST NOT 展示事实清单或任何解读
- **AND** 系统 SHALL 提供「重试」入口，且该入口不携带上一次的部分结果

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

# Design

## Context

参见 `proposal.md`。当前用户输入可能只写「他」：

```text
facts: 他一直没有回复
thoughts: 我觉得他不在乎我
```

`keyword_extractor` 只能从事实中识别主体；事实没有「男朋友」，因此输出 `不回消息`。CLI 召回泛化内容，语义重排只能丢弃，不能把 `used_keyword` 改成「男朋友 不回消息」。兜底直搜也只能使用 `不回消息`。

根因不是提取算法，而是**关系上下文没有进入请求**。

## Goals / Non-Goals

**Goals:**

- 分析前获取可靠的关系类型与主体，避免从「他/她」猜测。
- 关系已知时生成 `主体 + 行为` 查询，例如 `男朋友 不回消息`。
- 关系不确定时跳过 CLI，显示「补充关系后再匹配」，不提供宽泛直搜。
- 支持结果页内联补充关系，只重匹配锚点，不重跑三次 LLM。
- 语义重排使用显式关系类型；「其他」自由文本可映射/可选大类。
- 保持现有隐私边界：不发送原始 thoughts，不持久化候选内容。

**Non-Goals:**

- 不把关系选择做成聊天对话；使用结构化选择器。
- 不自动从「朋友圈点赞」等行为推断恋爱关系。
- 不重跑完整分析来做 rematch。
- 不引入数据库或跨进程共享 rematch 计数。
- 不改变现有三阶段分析、危机短路和结果页三出口。

## Decisions

### 1. 关系上下文模型

请求增加两个可选字段：

```python
relationship_type: Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
] | None

relationship_subject: str | None
```

- `relationship_type` 是语义重排使用的关系大类。
- `relationship_subject` 是查询主体，保留用户选择的词，例如「男朋友」「婆婆」「房东」。
- 「其他」不是类型枚举，而是输入方式：用户输入具体关系后，系统映射到上述类型；映射不到且未选大类时为 `unknown`。
- `None` 表示还没问过；`unknown` 表示用户明确选择不确定。

前端选项：

```text
男朋友 / 女朋友 / 伴侣 / 配偶
父母 / 子女
同事 / 领导
朋友
其他
不确定
```

映射：

```text
男朋友、女朋友、伴侣、配偶 -> romantic
父母、子女                 -> family
同事、领导                 -> work
朋友                       -> friend
其他                       -> 自由文本 + 自动/手动大类
不确定                     -> unknown
```

### 2. 分析前关系检测与澄清

新增确定性检测（不调用 LLM）：

```text
扫描 facts，再扫描 thoughts
  -> 找到明确关系词：男朋友/女朋友/伴侣/配偶/父母/妈妈/爸爸/
     子女/孩子/同事/领导/老板/朋友/对象/前男友/前女友...
  -> 同类型多个词：取最早出现的主体
  -> 出现多个不同类型：视为不确定，返回 needs_relationship
  -> 只有 他/她/对方/TA：返回 needs_relationship
```

显式关系（例如 facts 或 thoughts 出现「男朋友」）直接进入分析，不提问。若 facts 只写「他」但 thoughts 明确写「男朋友」，也直接使用「男朋友」，不提问。

新增预检状态：

```json
{
  "status": "needs_relationship",
  "message": "你说的“他”和你是什么关系？"
}
```

前端收到后展示关系选择器，不调用 `/api/analyses`；用户选择后再提交关系字段。

考虑过的替代方案：

- **始终显示关系选择器（A）**：可靠，但用户已写「男朋友」时仍要重复选择。
- **分析后自由文本追问**：太晚，可能浪费三次 LLM 与一次 CLI。
- **LLM 从事实推断关系**：无额外操作，但容易把「他」猜成「男朋友」，违背事实/推演分离。

### 3. 关键词提取注入关系主体

`extract_keywords` 增加可选 `relationship_subject`：

```text
找到行为 -> 如果请求有主体，使用 relationship_subject；
           否则从事实识别主体
输出：<主体> <行为>，例如 男朋友 不回消息
```

- 事实中的「他」不再决定查询词。
- 主体保留用户选择/输入的原词，不归一化为「伴侣」，除非用户自己选择「伴侣」。
- 抽象词黑名单、最多 3 个、去重规则不变。
- 关系为 `unknown` 时不提取查询主体，不调用 CLI。

### 4. `anchor_status` 与未知关系

`OkResponse` 增加：

```python
anchor_status: Literal["matched", "no_match", "needs_relationship"]
```

`AnchorIndexResult` 增加 `status`，服务层根据关系与索引结果返回：

| 条件 | status | used_keyword | anchor_keywords | anchor_indexes | CLI |
| --- | --- | --- | --- | --- | --- |
| 关系 unknown | `needs_relationship` | `null` | `[]` | `[]` | 不调用 |
| 关系已知，有索引 | `matched` | 实际查询词 | 派生词 | 索引 | 调用 |
| 关系已知，无索引/CLI 失败 | `no_match` | 实际查询词（若有） | 派生词 | `[]` | 调用 |

未知关系不搜索，避免消耗配额和展示宽泛错配。前端只显示「补充关系后再匹配」。

### 5. 语义重排使用显式关系类型

`AnchorIndexService` 与 `LLMAnchorReranker` 接收关系上下文：

- 用户关系类型优先使用请求中的 `relationship_type`。
- 只有缺失时才由模型从 facts 推断（正常路径不应缺失）。
- `unknown` 时不调用重排。
- 候选关系仍由模型判断；只有与显式类型和冲突性质都匹配才保留。
- `relationship_subject` 用于查询，不直接作为重排枚举。

「其他」的具体关系先做确定性映射：

```text
前男友/前女友/前任 -> romantic
婆婆/岳父/岳母/公公/亲戚 -> family
客户/领导/同事 -> work
同学/朋友 -> friend
房东/邻居/陌生人 -> stranger
```

未命中时前端显示可选大类；未选则 `unknown`，不调用 CLI。

### 6. Rematch 接口

新增：

```http
POST /api/anchors/rematch
```

请求：

```json
{
  "analysis_id": "an_...",
  "facts": [...],
  "perspectives": [...],
  "relationship_type": "romantic",
  "relationship_subject": "男朋友"
}
```

响应：

```json
{
  "anchor_status": "matched",
  "used_keyword": "男朋友 不回消息",
  "anchor_keywords": ["男朋友 不回消息"],
  "anchor_indexes": [...]
}
```

- 不接收/不发送原始 `thoughts`。
- 不重跑事实/解读/行动阶段。
- 只执行关键词提取、CLI、rerank。
- 每个 `analysis_id` 最多 2 次有效 rematch；使用进程内存计数 + 锁，TTL 30 分钟；进程重启重置。
- `unknown` 不计次、不调用 CLI，返回 `needs_relationship`。
- 超过次数返回 `429` 或 `409`，前端按钮禁用，不再调用 CLI。

考虑过的替代方案：

- **服务端缓存分析结果**：需要新的持久化/缓存层；当前客户端已持有 facts/perspectives，直接回传更简单。
- **重新调用 `/api/analyses`**：会重跑三次 LLM，成本高，不采用。

### 7. 前端流程

输入页：

- 增加提示：「写清关系、时间、具体行为和对方反应，会更容易匹配到相似经历。」
- 收到 `needs_relationship` 后展示 `RelationshipPicker`，不跳页、不进入聊天。
- `其他` 显示具体关系输入；可选关系大类；`不确定` 允许提交。
- 选择后把 `relationship_type` / `relationship_subject` 放入分析请求。

结果页：

- `anchor_status=matched`：现有索引面板。
- `anchor_status=no_match`：现有 `used_keyword` 直搜或普通空态。
- `anchor_status=needs_relationship`：显示「补充关系后再匹配」，不显示直搜按钮。
- 点击后内联展示同一个 `RelationshipPicker`；提交调用 rematch；只更新锚点区域和 sessionStorage 中的结果。
- 旧 sessionStorage 结果没有 `anchor_status` 时按 `no_match` 兼容。

`RelationshipPicker` 复用：

```text
props: value, onSubmit, allowUnknown, showCategory
```

### 8. 检测与歧义

- 明确关系词优先于代词。
- facts 与 thoughts 同时出现不同类型的关系词（例如「同事」和「男朋友」）时，返回 `needs_relationship`，让用户明确对象，避免选错。
- `对象` 归为 `romantic`；`前男友/前女友` 归为 `romantic`，主体保留原词。
- `婆婆/岳父/岳母` 归为 `family`。
- 无法判断时不猜，返回 `needs_relationship`。

## Risks / Trade-offs

- [关系选择增加一步操作] → 仅缺失时询问；预输入提示降低触发率。
- [检测误判] → 多个不同类型时要求澄清；不自动推断恋爱关系。
- [用户选择「不确定」后锚点为空] → 这是有意为之；提供 rematch 入口，不展示宽泛错配。
- [rematch 客户端可篡改 facts/perspectives] → 数据本身已展示；风险主要是 CLI 配额，使用每 analysis 2 次 + 每日上限控制。
- [内存计数重启丢失] → MVP 可接受；后续可换共享存储。
- [「其他」映射错误] → 显示可选大类允许覆盖；未映射不搜。
- [新增 `needs_relationship` 响应状态破坏旧客户端] → **BREAKING**；前端同步更新，旧客户端需升级。
- [旧 sessionStorage 缺少 `anchor_status`] → TypeScript 可选字段，旧结果按 `no_match` 处理。

## Migration Plan

1. 先加关系检测与 `needs_relationship`，保持不改变现有分析结果结构。
2. 加 `relationship_type/subject` 请求字段与关键词主体注入。
3. 加 `anchor_status` 与未知关系跳过 CLI。
4. 加 rematch 接口与前端结果页。
5. 加 `其他` 映射与选择器。
6. 更新文档与测试；旧客户端升级前不会发送关系字段，后端会返回 `needs_relationship`。

回滚：忽略关系字段并恢复 `anchor_status` 默认 `no_match`；关闭 rematch 路由；无数据迁移。

## Open Questions

无。D2、未知关系空态、其他关系自动映射 + 可选大类、rematch 2 次限制均已确定。

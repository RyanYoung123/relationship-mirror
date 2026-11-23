# Design

## Context

参见 `proposal.md`。当前链路是：

```text
facts/perspectives
  -> keyword_extractor
  -> Zhihu CLI
  -> sanitize_results
  -> anchor_indexes
```

关键约束：

- CLI 只返回索引元数据，`ContentText` 目前在清洗时立即丢弃。
- 关键词已经支持“主体 + 行为”，但行为词表缺少“没回消息”等口语表达；事实未命中时会回退到场景标签，导致主体丢失。
- 只有关键词匹配，无法区分“伴侣忙碌”与“陌生人厌烦”。
- API 是同步响应；新增 LLM 调用会直接增加延迟。
- 现有隐私约束要求正文/摘要不进入 API、日志或存储。

## Goals / Non-Goals

**Goals:**

- 补全口语行为词，保证 `对象因为太忙而没回消息` 输出 `对象 不回消息`。
- 在 CLI 候选交给前端前，执行一次关系类型 + 冲突性质的双轴语义重排。
- 表面匹配丢弃，内核匹配保留；不确定时丢弃。
- 重排超时/失败时返回空索引，不阻塞分析。
- 候选 `Title` / `ContentText` 只用于重排，不泄露到 API、日志或存储。

**Non-Goals:**

- 不新增第四次串行分析阶段；重排是锚点链路内部的独立调用。
- 不做多候选并行 LLM 调用；一次批量判断最多 5 条。
- 不在本 change 中改造 pipeline 并发；先测量，再决定是否与 action 阶段并行。
- 不做本地 embedding/向量库；复用现有 OpenAI 兼容 LLM 客户端。
- 不改变前端 `OkResponse` 契约或空态文案。

## Decisions

### 1. 先补关键词，再做语义重排

关键词层只负责召回，不负责最终判断。

新增行为词：

```text
没回消息、没回复、未回复、没理我、
微信不回、电话不接、敷衍、不主动、回避
```

匹配仍遵循：

```text
同一事实内找到主体 + 行为 -> "主体 行为"
只找到行为 -> "行为"
```

`对象因为太忙而没回消息` 不再因为行为词缺失而回退到 `已读不回 -> 不回消息`，而是输出 `对象 不回消息`。

考虑过的替代方案：

- **只做关键词优化**：无法区分“忙碌”与“厌烦”，不采用。
- **直接发送原始事实**：召回高但隐私差；继续只发送派生词。

### 2. 清洗前保留 `AnchorCandidate`

新增候选结构（内存中）：

```python
@dataclass(frozen=True)
class AnchorCandidate:
    id: int
    author_name: str
    question_title: str
    content_text: str
    answer_url: str
```

流程：

```text
raw CLI JSON
  -> parse_candidates()
       只保留 Answer
       校验作者 / 标题 / URL
       截断 title 200、content_text 500
  -> rerank(candidates)
  -> project_to_indexes(kept)
  -> AnchorIndex[]
```

`content_text` 只存在于重排调用期间；重排结束后候选对象不再被引用。`sanitize_results` 保留，供不经过重排的测试和兼容路径使用。

### 3. 双轴标签与精确匹配

关系类型：

```text
romantic / family / work / friend / stranger / unknown
```

冲突性质：

```text
busy_neglect / misunderstanding / disinterest / control /
betrayal / jealousy / boundary / avoidance / other
```

判定：

```text
keep = (candidate.relationship == user.relationship)
       AND (candidate.conflict == user.conflict)
```

- 任一为 `unknown`：丢弃。
- 关系相同但冲突不同：丢弃。
- 冲突相同但关系不同：丢弃。
- 事件词相同不构成保留理由。

“表面匹配”指事件词相同但关系或冲突不同；“内核匹配”指关系与冲突都一致，事件措辞可以不同。

考虑过的替代方案：

- **只用 LLM 的“像不像”分数**：不可稳定测试，容易漂移；不采用。
- **只匹配关系类型**：仍会把“伴侣忙碌”与“伴侣恶意冷暴力”混在一起；不采用。
- **允许多标签软匹配**：复杂度高，MVP 先精确匹配。

### 4. 一次批量 LLM 调用

新增 `AnchorReranker` 协议，生产实现 `LLMAnchorReranker`：

```python
class AnchorReranker(Protocol):
    def rerank(
        self,
        facts: Sequence[Fact],
        candidates: Sequence[AnchorCandidate],
    ) -> list[AnchorCandidate]: ...
```

请求内容：

- 用户侧：已清洗 facts；不发送 `thoughts`。
- 候选侧：`id`、`title`、`content_text`。
- 最多 5 条候选。
- 一个 system prompt + 一个 JSON user payload。

输出：

```json
{
  "user": {"relationship": "romantic", "conflict": "busy_neglect"},
  "decisions": [
    {
      "id": 0,
      "relationship": "stranger",
      "conflict": "disinterest",
      "keep": false
    }
  ]
}
```

后端再做一次防御性校验：即使模型返回 `keep=true`，只要关系或冲突与 `user` 不一致，仍然丢弃。非法 ID、重复 ID、缺字段、未知枚举都忽略该条。

### 5. Prompt 设计

新增 `src/mirror_api/prompts/anchor_rerank.md`，只输出 JSON，不解释。核心约束：

- 只根据提供的 facts 与候选标题/摘要判断，不补充外部知识。
- 关系类型与冲突性质必须从固定枚举中选择。
- 事件词相同但关系/冲突不同，判为 `keep=false`。
- 不确定时 `keep=false`。
- 不输出候选正文、作者或链接到解释字段。
- 不推测用户未提供的动机。

Prompt 不要求模型生成“理由”；减少输出 token 与主观漂移。

### 6. 超时、失败与降级

- `LLMRequest` 增加可选 `timeout_seconds`；重排请求默认 `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS=5`。
- `LLMAnchorReranker` 捕获超时、传输错误、JSON/Pydantic 校验失败，返回空列表。
- `AnchorIndexService` 在重排抛错时返回 `anchor_indexes=[]`，保留 `keywords` 与 `used_keyword`。
- 分析接口仍返回 200；前端使用既有 `used_keyword` 兜底。
- 不回退到未重排候选，避免把已知可能错配的结果展示给用户。

日志只记录：

```text
stage=anchor_rerank, duration_ms, candidates, kept, error_type
```

不记录 title、content_text、facts 或 `used_keyword`。

### 7. 配置与开关

```text
MIRROR_ANCHOR_RERANK_ENABLED=true
MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS=5
```

- `ENABLED=false` 时使用旧路径（不重排），用于降级/对比。
- 默认开启，符合“精确优先”。
- 复用现有模型与客户端，不新增依赖；后续可增加独立模型配置。

### 8. 性能策略

- MVP 保持同步：CLI 最多 3 秒 + 重排最多 5 秒。
- 先记录重排耗时、候选数和保留数，测量 p95。
- 如果重排使接口 p95 超出预算，再单独提案把锚点检索与 action 阶段并行；本 change 不做 pipeline 并发改造。
- 候选最多 5 条，摘要截断 500 字符，控制输入 token。
- 不做搜索/重排缓存，避免跨用户内容残留。

考虑过的替代方案：

- **确定性关系/冲突词表预过滤 + LLM 只处理模糊项**：性能更好，但需要维护两套分类器；作为后续优化，不进入本 change。
- **每条候选一次 LLM 调用**：延迟与成本高；不采用。
- **异步返回后补锚点**：需要 SSE/轮询，改动过大；不采用。

### 9. 兼容与回滚

- `OkResponse` 不变；只是 `anchor_indexes` 可能更少或为空。
- `sanitize_results` 保留，旧测试无需重写。
- `AnchorIndexService` 的 reranker 可选注入；未注入时保持旧行为，便于测试与灰度。
- 回滚：设置 `MIRROR_ANCHOR_RERANK_ENABLED=false` 或移除 reranker 注入；无数据迁移。
- 隐私回滚：关闭重排后不再发送候选摘要给 LLM。

## Risks / Trade-offs

- [LLM 标签漂移或误判] → 固定枚举、精确匹配、`unknown` 丢弃、结构化输出校验；测试覆盖表面/内核场景。
- [新增调用拖慢响应] → 5 秒超时、批量 5 条、记录 p95；必要时后续并行化。
- [过度过滤导致锚点经常为空] → 用户明确接受“宁可不展示错配”；保留 `used_keyword` 直搜兜底。
- [候选摘要发送给外部模型] → 只发送标题/摘要，不发送 thoughts；不落盘、不记日志；配置可关闭。
- [真实 CLI 字段变化] → 继续兼容 `ContentText` / `Title` / `AuthorName` 等别名；真实响应测试。
- [模型输出非 JSON] → 视为重排失败，返回空索引，不阻塞分析。
- [内容版权/条款风险] → 仅内部判断，不展示、不持久化；上线前确认模型供应商条款。

## Migration Plan

1. 先补行为词与测试，确保 `对象 不回消息`。
2. 引入 `AnchorCandidate` / `parse_candidates`，保持 `sanitize_results` 兼容。
3. 新增 reranker、prompt、LLM stage 与超时。
4. 在 `AnchorIndexService` 注入 reranker；`create_app` 按配置启用。
5. 增加 fake reranker 测试与隐私测试。
6. 更新文档与 `.env.example`，跑全量回归。
7. 回滚通过关闭配置或移除注入完成。

## Open Questions

无。关系/冲突枚举、精确匹配、5 秒超时与 fail-closed 已确定；后续若需要软匹配或并发优化，另开 change。

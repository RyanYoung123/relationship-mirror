# Proposal

## Why

当前锚点链路的主要瓶颈不是视觉，而是召回覆盖与可验证性：

- 关键词仍依赖有限词表和少量领域规则。用户换一种叙述方式时，`extract_keywords` 可能返回空列表，直接跳过 CLI，最终呈现 `no_match`。
- `LLMAnchorReranker` 虽然会判断关系与冲突，但没有利用显式冲突域；关系正确也可能召回表面相似、内核不同的内容。
- 空态话题只按关系类型推荐，无法区分「朋友借钱不还」和「同事抢功」这类具体冲突。
- 默认测试主要验证实现路径，缺少真实 CLI 的召回指标，无法区分「没有合适查询词」与「CLI/内容侧确实没有结果」。

本变更用**结构化冲突域**提升覆盖，同时用真实 CLI 验收证明命中率确实改善，而不是继续无限扩写关键词表。

## What Changes

- **确定性优先的冲突域识别**：先运行现有确定性关键词/领域规则；只有提取不到有效查询词时，才调用一次结构化 `ConflictDomainResolver`。resolver 读取已清洗 facts 与 perspectives，不发送原始 `thoughts`。
- **受限输出与证据校验**：resolver 只允许输出预置 `conflict_domain`、`evidence`、`confidence`，不允许生成自由搜索词或 URL。证据必须能在 facts 或 perspectives 文本中找到，低置信度、超时或非法输出一律回退 `no_match`。
- **确定性查询模板**：按冲突域和规范化关系主体生成真实 CLI 查询。覆盖 `debt`、`work_credit`、`no_reply`、`belittle`、`control`、`boundary`、`jealousy`、`betrayal`、`avoidance`、`misunderstanding`、`other`；`other` 不伪造查询词。保留现有 `used_keyword` 与实际 `--query` 一致的契约。
- **显式冲突域参与语义重排**：rerank 支持可选 `conflict` 参数，优先使用 resolver 或确定性规则给出的冲突域，未提供时保留模型自身判断。领域枚举仅增量增加 `debt` 与 `work_credit`，其余冲突分类保持兼容。
- **冲突域话题推荐**：`anchor_topic` 增量增加 `friend_debt` 与 `work_credit`，分别映射到「朋友关系与金钱」「职场功劳与沟通」。其他领域沿用关系类型话题，旧缓存仍回退 `general`。
- **真实召回验收**：扩展 opt-in live 测试，按冲突域记录查询、返回数量与状态，验证债务和职场功劳样例均有真实 Answer；默认 CI 仍跳过，只有 `ZHIHU_CLI_LIVE=1` 才消耗 CLI 配额。
- **回归与文档**：补充 resolver fake、领域映射、API/前端 topic、真实召回测试及 `docs/anchors.md`、`docs/api.md`、`docs/verification.md`。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `zhihu-cli-anchor-indexing`: 结构化冲突域兜底、确定性查询模板、显式冲突域重排、领域话题推荐与真实召回验收。

## Impact

- 后端：新增 `ConflictDomainResolver`、受限 prompt/schema 与 fake；扩展 `keyword_extractor`、`anchor_index`、`anchor_rerank`、rematch 和 API topic 映射。
- API：仅增量扩展 `anchor_topic` 枚举，新增 `friend_debt` / `work_credit`；不新增公开查询文本字段，不改变 `used_keyword` 的实际 CLI 契约。
- 前端：`anchorTags.ts` 新增两种话题标签与 URL；`AnalysisResult` 保持四态、直搜和无据降级逻辑。
- LLM：仅在确定性关键词为空时增加一次结构化冲突域调用；已有有效关键词时不增加模型成本，失败不阻塞分析主流程。
- 测试：新增 resolver 单测、查询模板、显式冲突域 rerank、API/前端 topic 和 opt-in 真实召回；完整运行既有 pytest 与 Playwright。
- 隐私：不发送原始 `thoughts`，不记录原始事实、候选正文、关键词或证据；不新增持久化存储。
- 依赖：无新增运行时依赖。

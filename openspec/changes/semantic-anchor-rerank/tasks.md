# Tasks

## 1. 补全口语行为词

- [x] 1.1 先写失败测试：`对象因为太忙而没回消息` → `对象 不回消息`，`伴侣最近很敷衍` → `伴侣 敷衍`，`男朋友没回消息` → `男朋友 不回消息`；验证：`uv run pytest tests/test_keyword_extractor.py -q` 先 RED。
- [x] 1.2 扩展 `src/mirror_api/keyword_extractor.py` 的行为词：`没回消息`、`没回复`、`未回复`、`没理我`、`微信不回`、`电话不接`、`敷衍`、`不主动`、`回避`；保持主体优先与抽象词黑名单；验证：`uv run pytest tests/test_keyword_extractor.py -q` 通过。
- [x] 1.3 更新 `docs/anchors.md` 的关键词示例，加入 `对象因为太忙而没回消息 -> 对象 不回消息` 与 `伴侣 敷衍`；验证：示例与测试断言一致。

## 2. 候选解析与隐私边界

- [x] 2.1 先写失败测试：真实 `Data.Items` 中同时包含 `Title`、`ContentText`、`AuthorName`、`Url`、`ContentType=Answer` 时，解析候选保留 `content_text`，但最终 `AnchorIndex` 不包含它；验证：测试先 RED。
- [x] 2.2 在 `src/mirror_api/anchor_index.py` 新增 `AnchorCandidate` 与 `parse_candidates()`：只保留 Answer、校验作者/标题/URL、截断 title 200 与 content_text 500；保留 `sanitize_results` 作为兼容路径；验证：`uv run pytest tests/test_anchor_index.py -q` 中候选解析与旧清洗测试通过。
- [x] 2.3 增加隐私测试：`ContentText` 不出现在 `AnchorIndex`、API 响应、日志或错误信息中；验证：对应 unit/API 测试通过。
- [x] 2.4 更新 `docs/zhihu-api.md`：说明 `ContentText` 仅可短暂用于内部重排，不返回前端、不写日志、不持久化；验证：文档与 `AnchorCandidate` 字段一致。

## 3. 语义重排器与 Prompt

- [x] 3.1 为 `LLMRequest` 增加可选 `timeout_seconds`，并让 `OpenAICompatibleClient` 在设置时传给 `chat.completions.create`；新增测试断言超时参数被传递；验证：`uv run pytest tests/test_llm_client.py -q` 通过。
- [x] 3.2 新增 `src/mirror_api/prompts/anchor_rerank.md`，固定关系/冲突枚举、表面匹配拒绝、`unknown` 丢弃、只输出 JSON；新增 `build_anchor_rerank_request()`，请求只含 facts、候选 id/title/content_text，不含 thoughts；验证：`uv run pytest tests/test_prompts.py -q` 通过。
- [x] 3.3 新增 `src/mirror_api/anchor_rerank.py`：`AnchorReranker` 协议、Pydantic 响应模型、`LLMAnchorReranker`；模型返回 `keep=true` 但关系/冲突与用户不一致时仍丢弃；非法 ID、未知枚举、非 JSON 全部安全失败；验证：新增 `tests/test_anchor_rerank.py`，覆盖表面丢弃、内核保留、关系不同、unknown、超时/报错。
- [x] 3.4 增加重排日志测试：只记录 stage、耗时、候选数、保留数、错误类型；日志中不出现 title、content_text、facts 或 used_keyword；验证：`uv run pytest tests/test_anchor_rerank.py -q -k "privacy or log"` 通过。
- [x] 3.5 更新 `docs/anchors.md` 的“表面匹配 / 内核匹配”说明与关系/冲突枚举；验证：文档术语与 prompt 枚举一致。

## 4. 服务接线、配置与 API

- [x] 4.1 修改 `AnchorIndexService`：解析候选后调用注入的 reranker，只把保留候选投影为 `AnchorIndex`；reranker 抛错/超时返回空索引，保留 `used_keyword`；验证：`uv run pytest tests/test_anchor_index.py -q -k "rerank or service"` 通过。
- [x] 4.2 在 `config.py` 增加 `anchor_rerank_enabled: bool = True` 与 `anchor_rerank_timeout_seconds: float = 2.0`；在 `create_app` 中按配置构造 `LLMAnchorReranker` 并注入；验证：`uv run pytest tests/test_llm_client.py tests/test_api.py -q -k "rerank or config"` 通过。
- [x] 4.3 更新 `.env.example`，增加 `MIRROR_ANCHOR_RERANK_ENABLED=true` 与 `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS=2`；验证：配置项与 `config.py` 一致。
- [x] 4.4 更新 `docs/api.md` 的配置表与响应说明：`anchor_indexes` 可能因重排为空，`used_keyword` 语义不变；验证：文档与 API 测试一致。
- [x] 4.5 增加 API 测试：CLI 有候选但 reranker 全部丢弃时，响应 200、`anchor_indexes=[]`、`used_keyword` 保留；reranker 报错时同样降级；验证：`uv run pytest tests/test_api.py -q -k "rerank or anchor"` 通过。

## 5. 文档、性能记录与全量回归

- [x] 5.1 在 `docs/verification.md` 增加 surface/core 重排证据、隐私断言、超时降级与配置说明；验证：文档命令与实际测试命令一致。
- [x] 5.2 记录重排耗时基线：用 fake reranker 或本地可控延迟测试记录单次重排耗时与候选数；若无法稳定测量，记录“待真实模型环境测量”并保留日志字段；验证：`docs/verification.md` 有明确记录。
- [x] 5.3 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate semantic-anchor-rerank --strict` 全部通过；把实际输出写入 `docs/verification.md`。

## Workflow follow-up

- 实现完成并通过 review 后归档 `semantic-anchor-rerank`。
- 归档前确认表面匹配丢弃、内核匹配保留、超时 fail-closed、ContentText 不泄露均有测试覆盖。
- 归档后确认主 spec 同时保留“具体关键词”和“语义重排”两层要求。

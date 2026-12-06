# Tasks

## 1. RED：后端契约测试

- [x] 1.1 新建 `tests/test_conflict_domain.py`，覆盖 resolver 接受合法 `debt` / `work_credit`、拒绝低置信度、证据不在 facts/perspectives 中、非法 JSON、超时、`other`；覆盖 `query_for_conflict` 十一个领域与主体归一化（`好朋友`→`朋友`、`老员工`→`同事`）；验证：`uv run pytest tests/test_conflict_domain.py` 先 RED。
- [x] 1.2 扩展 `tests/test_keyword_extractor.py`：确定性关键词命中时 `conflict_from_keywords` 返回 `debt` / `work_credit`，其余返回 `None`；验证：先 RED。
- [x] 1.3 扩展 `tests/test_anchor_index.py`：关键词为空时 resolver 只调用一次；合法领域用模板词调用 CLI 且 `used_keyword` 与 `--query` 完全一致；resolver 失败/`other`/证据非法时不调用 CLI 且状态 `no_match`；关键词非空时不调用 resolver；`AnchorIndexResult.conflict` 正确传递；验证：先 RED。
- [x] 1.4 扩展 `tests/test_anchor_rerank.py`：`conflict=debt` / `work_credit` 写入请求并覆盖模型 `user.conflict`；候选冲突域不匹配时丢弃；未传 `conflict` 时保持原行为；验证：先 RED。
- [x] 1.5 扩展 `tests/test_relationship.py` 与 `tests/test_api.py`：`debt`→`friend_debt`、`work_credit`→`work_credit`；其他领域沿用关系话题；`error` / `needs_relationship` 时 `anchor_topic=null`；验证：先 RED。
- [x] 1.6 运行 `uv run pytest tests/test_conflict_domain.py tests/test_keyword_extractor.py tests/test_anchor_index.py tests/test_anchor_rerank.py tests/test_relationship.py tests/test_api.py`，记录 RED 输出；验证：失败原因来自缺失实现而非测试语法。

## 2. 结构化冲突域模块

- [x] 2.1 新建 `src/mirror_api/conflict_domain.py`：定义 `ConflictDomain` 枚举、`ConflictResolution`、`ConflictDomainResolver` 协议、`QUERY_BEHAVIOR`、`normalize_subject`、`query_for_conflict`、`conflict_from_keywords`；验证：1.1/1.2 转为 GREEN。
- [x] 2.2 在同一模块实现 `LLMConflictDomainResolver`：只接收 facts/perspectives，严格 JSON 解析，证据子串校验，置信度阈值，`other` 拒绝，异常静默返回 `None`，日志只含 `error_type`；验证：1.1 全部 GREEN。
- [x] 2.3 新增 `src/mirror_api/prompts/conflict_domain.md`：固定枚举、只输出 JSON、证据必须原文可定位、不输出自由查询词或 URL；验证：prompt 测试或 resolver fake 测试通过。
- [x] 2.4 在 `src/mirror_api/prompts.py` 注册 `conflict_domain` stage 并新增 `build_conflict_domain_request`；验证：`tests/test_prompts.py` 与 1.1 GREEN。
- [x] 2.5 在 `src/mirror_api/config.py` 增加 `anchor_conflict_llm_enabled`、`anchor_conflict_llm_timeout_seconds`、`anchor_conflict_llm_min_confidence`；验证：`uv run pytest tests/test_contracts.py tests/test_conflict_domain.py` 通过。

## 3. 接入锚点服务

- [x] 3.1 扩展 `src/mirror_api/anchor_index.py` 的 `CandidateReranker` 协议与 `AnchorIndexService`：新增可选 `domain_resolver`，关键词为空时调用一次，接受结果后生成模板查询词；验证：1.3 GREEN。
- [x] 3.2 在 `AnchorIndexResult` 增加 `conflict` 字段；确定性关键词命中时用 `conflict_from_keywords` 推断，resolver 路径使用解析结果；验证：1.3 的冲突传递断言通过。
- [x] 3.3 把 `conflict` 传入 rerank；resolver 失败、`other`、证据非法或无模板时不调用 CLI，返回既有 `no_match`；验证：1.3/1.4 GREEN。
- [x] 3.4 在 `src/mirror_api/main.py` 装配 `LLMConflictDomainResolver` 并注入 `AnchorIndexService`；验证：`uv run pytest tests/test_api.py` 通过。

## 4. 重排、话题与 API

- [x] 4.1 扩展 `src/mirror_api/anchor_rerank.py`：`Conflict` 增加 `debt` / `work_credit`，协议与实现增加 `conflict` 参数，显式值优先于模型判断；验证：1.4 GREEN。
- [x] 4.2 更新 `src/mirror_api/prompts/anchor_rerank.md` 与 `build_anchor_rerank_request`：加入 `user_conflict`、新枚举与匹配规则；验证：1.4 GREEN。
- [x] 4.3 扩展 `src/mirror_api/relationship.py`：`AnchorTopic` 增加 `friend_debt` / `work_credit`，`topic_for_relationship` 支持冲突域优先；验证：1.5 GREEN。
- [x] 4.4 更新 `src/mirror_api/api/analyses.py` 与 `api/anchors.py`，把 `anchor_result.conflict` 传给话题映射，保持 `error` / `needs_relationship` 为 `null`；验证：1.5 GREEN。

## 5. 前端话题增量

- [x] 5.1 先扩展 `web/e2e/anchor-index.spec.ts`：`friend_debt` 显示「去「朋友关系与金钱」看看」并打开对应 URL；`work_credit` 显示「去「职场功劳与沟通」看看」；旧缓存仍回退通用话题；验证：先 RED。
- [x] 5.2 更新 `web/lib/types.ts` 的 `AnchorTopic` 与 `web/lib/anchorTags.ts` 的 `TOPIC_LINKS`，加入两个新话题；验证：5.1 GREEN。
- [x] 5.3 运行 `npm --prefix web run typecheck` 与 `npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts`，确认既有四态、直搜、抽屉和空态插画不回归。

## 6. 真实召回验收与文档

- [x] 6.1 扩展 `tests/test_zhihu_cli_live.py`：加入 `朋友 借钱不还` 与冲突域记录，输出 `scenario/conflict_domain/query/candidate_count/status`，断言至少一条 Answer，且记录不含正文或证据；验证：默认 `uv run pytest tests/test_zhihu_cli_live.py` 显示 skipped。
- [x] 6.2 更新 `docs/anchors.md`：记录确定性优先、resolver 兜底、查询模板、冲突域 rerank、两个新话题与真实召回验收；验证：文档与 spec 一致。
- [x] 6.3 更新 `docs/api.md`：补充 `anchor_topic` 新枚举与 `friend_debt` / `work_credit` 的触发条件；验证：无虚假字段或自由查询词描述。
- [x] 6.4 更新 `docs/verification.md`：记录 RED/GREEN、live 默认跳过、全量回归实际输出；验证：命令与结果可复现。

## 7. 全量回归与收尾

- [x] 7.1 执行 `uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`，全部通过并记录实际输出。
- [x] 7.2 执行 `npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`，全部通过并记录实际输出。
- [x] 7.3 执行 `openspec validate conflict-domain-anchor-recall --strict` 与 `openspec validate --all --strict`，确认规划完整。
- [x] 7.4 确认 `used_keyword` 实际查询契约、CLI argv/超时/配额、rerank fail-closed、rematch 2 次限制与隐私边界均未被改动；将变更留待 review 后归档。

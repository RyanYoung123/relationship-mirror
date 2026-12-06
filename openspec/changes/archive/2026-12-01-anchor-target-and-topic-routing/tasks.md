# Tasks

## 1. 关系词表与目标归属

- [x] 1.1 先写失败测试：扩展 `tests/test_relationship.py`，覆盖「我半年前借给好朋友 5000 块钱」→ `friend / 好朋友`、「同组的老员工抢在我前面发言。领导听了频频点头」→ `work / 老员工`，以及 `普通朋友都不如`、`他发小`、`他朋友`、`他的好朋友` 仍不自动判定；验证：`uv run pytest tests/test_relationship.py -q` 先 RED。
- [x] 1.2 扩展 `src/mirror_api/relationship.py`：增加关系词表（好友/好朋友/老员工等）、查询主体归一化、第一人称动作/介词模式、同组/同部门角色模式与高置信度优先级；验证：`uv run pytest tests/test_relationship.py -q` 通过。
- [x] 1.3 补 API 预检回归：`/api/intake/validate` 对「借给好朋友」和「同组的老员工」不再返回 `needs_relationship`，且不调用 LLM；验证：`uv run pytest tests/test_api.py -q -k "relationship or intake"` 通过。
- [x] 1.4 更新 `docs/anchors.md` 与 `README.md` 的关系检测说明，写入同义词、目标优先与负例；验证：示例与测试断言一致。

## 2. LLM 低置信度兜底

- [x] 2.1 先写失败测试：新增 fake resolver，覆盖高置信度输入 0 次调用、模糊输入调用 1 次、证据不存在、低置信度、超时和非法 JSON 均回退 `needs_relationship`；验证：`uv run pytest tests/test_relationship_resolver.py -q` 先 RED。
- [x] 2.2 新增 `RelationshipResolver` 协议、结构化 Prompt 与 LLM 实现；输出必须包含 `relationship_type`、`relationship_subject`、`evidence`、`confidence`，证据必须是输入子串；高置信度路径不得调用；验证：`uv run pytest tests/test_relationship_resolver.py -q` 通过。
- [x] 2.3 将 resolver 注入预检路径：调整 `api/intake.py` 的 `decide` 与 `api/analyses.py` 的调用方式，使用 app state 便于测试替换；增加 `MIRROR_RELATIONSHIP_LLM_TIMEOUT_SECONDS`（默认 2 秒）与置信度阈值配置；验证：`uv run pytest tests/test_api.py -q -k "relationship"` 通过。
- [x] 2.4 补隐私与失败日志测试：resolver 超时/异常只记录异常类型，不记录 facts、thoughts 或 evidence；验证：`uv run pytest tests/test_relationship_resolver.py tests/test_api.py -q` 通过。
- [x] 2.5 更新 `README.md` 隐私说明与 `docs/api.md` 的关系预检/LLM 兜底说明；验证：文档命令与配置项和实现一致。

## 3. 债务/职场关键词与查询主体

- [x] 3.1 先写失败测试：扩展 `tests/test_keyword_extractor.py`，覆盖借钱不还样例 → `朋友 借钱不还`、职场功劳样例 → `同事 抢功`、`好朋友/老员工` 查询主体归一化；加入「按时还钱」「正常分享方案」负例；验证：`uv run pytest tests/test_keyword_extractor.py -q` 先 RED。
- [x] 3.2 修改 `src/mirror_api/keyword_extractor.py`：增加跨事实的债务域与职场功劳域规则、查询主体归一化、场景标签映射；保持抽象词过滤、去重与最多 3 个；验证：`uv run pytest tests/test_keyword_extractor.py -q` 通过。
- [x] 3.3 补服务层/API 回归：两个样例实际生成 `used_keyword`、调用 CLI 参数为归一化后的词；验证：`uv run pytest tests/test_anchor_index.py tests/test_api.py -q -k "keyword or anchor"` 通过。
- [x] 3.4 增加可选真实 CLI 召回测试：`ZHIHU_CLI_LIVE=1` 时验证 `朋友 借钱不还` 与 `同事 抢功` 至少各返回 1 条 Answer，默认跳过；验证：`uv run pytest tests/test_zhihu_cli_live.py -q`。
- [x] 3.5 更新 `docs/anchors.md` 的关键词示例、负例与真实召回说明；验证：示例与测试断言一致。

## 4. 后端 `anchor_topic` 契约

- [x] 4.1 先写失败测试：`tests/test_contracts.py` 与 `tests/test_api.py` 覆盖 `anchor_topic` 六种取值、`needs_relationship`/`error` 为 `null`、rematch 更新 topic、旧缓存默认 `general`；验证：`uv run pytest tests/test_contracts.py tests/test_api.py -q -k "topic or rematch"` 先 RED。
- [x] 4.2 修改 `src/mirror_api/schemas.py`、`anchor_index.py` 或关系层，为 `OkResponse` 与 `AnchorRematchResponse` 增加可选 `anchor_topic`；验证：`uv run pytest tests/test_contracts.py tests/test_api.py -q -k "topic or rematch"` 通过。
- [x] 4.3 更新 `docs/api.md` 的响应字段、rematch 字段与六种 topic 语义；验证：示例 JSON 与实际响应一致。

## 5. 前端话题路由

- [x] 5.1 先写失败测试：更新 `web/e2e/anchor-index.spec.ts`，覆盖 `anchor_topic=work` 显示「职场沟通与边界」、`friend` 显示「朋友关系与沟通」、缺字段回退「人际关系与沟通」，且工作/朋友场景都不出现「亲密关系与沟通」；验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 先 RED。
- [x] 5.2 修改 `web/lib/types.ts`、`web/lib/anchorTags.ts`、`web/components/AnalysisResult.tsx`：按 `anchor_topic` 映射标签与 `zhihuSearchUrl`，旧缓存回退 `general`；验证：`npm --prefix web run typecheck` 通过。
- [x] 5.3 更新 `web/e2e/fixtures.ts` 与话题 URL 单元测试，覆盖六种 topic 与 URL 编码；验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts` 通过。
- [x] 5.4 更新 `README.md` 与 `docs/anchors.md` 的话题推荐表，删除固定「亲密关系」表述；验证：文档与前端断言一致。

## 6. 集成与回归

- [x] 6.1 后端全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api` 全部通过。
- [x] 6.2 前端全量回归：`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e` 全部通过。
- [x] 6.3 更新 `docs/verification.md`，记录关系目标、LLM 兜底、关键词域、topic 路由与真实 CLI 召回的实测输出；验证：命令与结果可复现。
- [x] 6.4 OpenSpec 校验：`openspec validate anchor-target-and-topic-routing --strict` 与 `openspec validate --all --strict` 通过。

## Workflow follow-up

- 实现完成并通过 review 后归档 `anchor-target-and-topic-routing`。
- 归档前确认关系目标、LLM 兜底、债务/职场关键词、话题路由均有自动化覆盖。
- 归档后确认主 spec 保留 `anchor_topic`、`used_keyword` 契约与 rematch 2 次限制。

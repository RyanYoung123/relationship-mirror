# Tasks

## 1. 关系检测与预检

- [x] 1.1 先写失败测试：facts/thoughts 含「男朋友」时不返回 `needs_relationship`；只含「他」时返回 `needs_relationship` 且不调用 LLM；facts 只写「他」但 thoughts 写「男朋友」时使用「男朋友」；验证：`uv run pytest tests/test_intake.py -q` 先 RED。
- [x] 1.2 新增确定性关系检测模块：扫描 facts/thoughts，识别明确关系词、代词与多类型冲突；多个不同类型时返回 `needs_relationship`；不调用 LLM；验证：`uv run pytest tests/test_intake.py -q` 通过。
- [x] 1.3 在 `schemas.py` 增加 `NeedsRelationshipResponse`，并加入 `IntakeValidateResponse`；`api/intake.py` 返回该状态；验证：`uv run pytest tests/test_contracts.py tests/test_intake.py tests/test_api.py -q` 通过。
- [x] 1.4 实现「其他」关系文本校验与确定性映射：前男友→romantic、婆婆→family、房东→stranger；空文本拒绝；无法映射且未选大类时 `unknown`；验证：新增 `tests/test_relationship.py` 并通过。
- [x] 1.5 更新 `docs/api.md` 与 `README.md` 的关系预检说明；验证：`needs_relationship` 与选项列表和实现一致。

## 2. 请求契约与关键词注入

- [x] 2.1 为 `AnalyzeRequest` / `IntakeValidateRequest` 增加可选 `relationship_type` 与 `relationship_subject`；验证：`uv run pytest tests/test_contracts.py -q` 通过。
- [x] 2.2 `/api/analyses` 在关系缺失且 facts/thoughts 无显式关系时返回 `needs_relationship`，MUST NOT 调用 LLM 或 CLI；验证：`uv run pytest tests/test_api.py -q -k "relationship or needs"` 通过。
- [x] 2.3 修改 `keyword_extractor.py`：接受 `relationship_subject`，事实只有「他」时输出「男朋友 不回消息」；「婆婆」保留原词；抽象词黑名单继续生效；验证：`uv run pytest tests/test_keyword_extractor.py -q` 通过。
- [x] 2.4 让 `AnchorIndexService` 接收关系上下文并传入关键词提取；关系已知时使用主体，未知时不提取查询词；验证：`uv run pytest tests/test_anchor_index.py -q -k "relationship or unknown"` 通过。
- [x] 2.5 更新 `docs/anchors.md` 的关键词示例与关系主体说明；验证：示例与测试断言一致。

## 3. `anchor_status` 与未知关系

- [x] 3.1 为 `OkResponse` 增加 `anchor_status: matched | no_match | needs_relationship`；验证：`uv run pytest tests/test_contracts.py -q` 通过。
- [x] 3.2 修改 `AnchorIndexResult` / `AnchorIndexService`：关系 `unknown` 时返回 `needs_relationship`、`used_keyword=null`、`anchor_keywords=[]`、`anchor_indexes=[]`，且不调用 CLI；验证：`uv run pytest tests/test_anchor_index.py -q -k "unknown or status"` 通过。
- [x] 3.3 关系已知但 CLI/rerank 无结果时返回 `no_match`，保留实际 `used_keyword`；验证：`uv run pytest tests/test_anchor_index.py -q` 通过。
- [x] 3.4 API 响应透传 `anchor_status`；增加未知关系 200、无 CLI、无直搜数据的测试；验证：`uv run pytest tests/test_api.py -q -k "anchor_status or unknown"` 通过。
- [x] 3.5 语义重排接收显式 `relationship_type`，不再从「他」推断；`unknown` 不调用重排；验证：`uv run pytest tests/test_anchor_rerank.py -q -k "explicit or unknown"` 通过。

## 4. Rematch 接口

- [x] 4.1 新增 `AnchorRematchRequest` / `AnchorRematchResponse` 与 `POST /api/anchors/rematch`；请求包含 analysis_id、facts、perspectives、关系上下文；验证：`uv run pytest tests/test_api.py -q -k "rematch"` 先 RED，再通过。
- [x] 4.2 rematch 只执行关键词提取、CLI 与 rerank，不调用事实/解读/行动 LLM；验证：测试断言 fake LLM 调用次数为 0。
- [x] 4.3 实现内存 rematch 限制器：每个 analysis_id 最多 2 次，TTL 30 分钟，线程锁；第 3 次拒绝且不调用 CLI；`unknown` 不计次；验证：新增 `tests/test_rematch_limiter.py` 并通过。
- [x] 4.4 rematch 支持「其他」关系：婆婆→family、前男友→romantic；查询主体保留原词；验证：`uv run pytest tests/test_api.py -q -k "rematch or other"` 通过。
- [x] 4.5 更新 `docs/api.md` 的 rematch 契约与次数限制；验证：文档与实际响应一致。

## 5. 前端关系选择与结果页状态

- [x] 5.1 修改 `web/lib/types.ts`：增加关系字段、`NeedsRelationshipResponse`、`anchor_status`、rematch 请求/响应类型；验证：`npm --prefix web run typecheck` 通过。
- [x] 5.2 新增 `RelationshipPicker.tsx`：选项、其他自由文本、可选关系大类、不确定；验证：新增组件测试或 e2e 断言选项与提交值。
- [x] 5.3 修改 `IntakeForm` / `page.tsx`：预检返回 `needs_relationship` 时展示选择器；选择后带关系字段重新提交；不进入结果页；验证：`npm --prefix web run test:e2e -- e2e/intake.spec.ts` 通过。
- [x] 5.4 修改 `AnalysisResult.tsx`：`anchor_status=needs_relationship` 时只显示「补充关系后再匹配」，不显示直搜；点击打开内联选择器；验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 通过。
- [x] 5.5 实现 rematch 前端调用：提交后只更新锚点区域与 sessionStorage；显示加载/错误状态；验证：e2e 断言 `window` 未跳转、分析接口未被再次调用。
- [x] 5.6 更新 e2e fixtures：覆盖 `needs_relationship`、known relation、`其他`、rematch 成功/超限；验证：`npm --prefix web run test:e2e` 通过。

## 6. 文档与全量回归

- [x] 6.1 更新 `docs/api.md`、`docs/anchors.md`、`docs/zhihu-api.md`、`README.md`：关系预检、`anchor_status`、rematch、未知关系无直搜；验证：文档命令与实现一致。
- [x] 6.2 更新 `docs/verification.md`：记录关系检测、关键词注入、未知关系、rematch 限额与前端状态证据；验证：命令可执行。
- [x] 6.3 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate relationship-aware-anchor-query --strict` 全部通过；记录实际输出。

## Workflow follow-up

- 实现完成并通过 review 后归档 `relationship-aware-anchor-query`。
- 归档前确认 `needs_relationship`、未知关系跳过 CLI、rematch 2 次限制、其他关系映射与前端无直搜状态均有测试覆盖。
- 归档后确认主 spec 同时保留关系上下文、关键词主体注入、语义重排与锚点状态。

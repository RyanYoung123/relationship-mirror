# Tasks

## 1. 加载时间轴与 4.5 秒底线

- [x] 1.1 先改失败测试：更新 `web/e2e/empathy-transition.spec.ts`，覆盖 0–1.5s 第一句、1.5–3.5s 第二句（完整 2.0s）、3.5s 起第三句、接口 2s 返回时结果页不得早于 4.5s 出现、接口 6s 返回时约 6s 卸载；`reducedMotion` 下保留相同时间点；验证：`npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts` 先 RED。
- [x] 1.2 修改 `web/components/EmpathyTransition.tsx`：增加第三句 `EMPATHY_LINE_3` 与 `empathy-line-3`，在 1.5s 切第一句、3.5s 切第三句，导出 `EMPATHY_MIN_VISIBLE_MS = 4500`；移除「1.8s 完成」语义，组件只负责时间轴；验证：组件在 4.5s 前不消失。
- [x] 1.3 在 `web/app/globals.css` 增加 `.empathy-dots` 呼吸动画（2.4s 无限循环，仅透明度变化），并在 `prefers-reduced-motion: reduce` 下关闭动画；验证：e2e 断言第三句可见且无 Spinner。
- [x] 1.4 重构 `web/app/page.tsx`：删除 `waiting` 视图、`EMPATHY_WAITING_AT_MS` 与独立等待遮罩；`runAnalysis` 先捕获接口结果/异常，再等待 `EMPATHY_MIN_VISIBLE_MS` 剩余时间，最后统一应用响应；接口 6s 返回时不得额外等待；验证：快/慢响应两条 e2e 通过。
- [x] 1.5 回归短路路径：预检 `needs_revision`、`crisis` 不进入遮罩；`/api/analyses` 返回 `needs_relationship`、`stop_loss`、`error` 时仍遵守 4.5s 底线；验证：`npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts e2e/safety-stop.spec.ts e2e/copy-boundary.spec.ts` 通过。

## 2. 全局重置与刷新即焚

- [x] 2.1 先写失败测试：新增 `web/e2e/reset.spec.ts`，覆盖输入页重置清空两个 textarea、结果页重置回到 `intake`、`mirror:last-result` 被清除、`mirror:splash-seen` 保持 `"1"`、重置不调用 `/api/analyses` 或 `/api/anchors/rematch`；验证：先 RED。
- [x] 2.2 新增 `web/components/ResetControl.tsx`：文字「清空并重新开始」，`data-testid="reset-control"`，次级文本样式；在 `intake` 与 `result` 视图渲染，结果页放在 `ResultActions` 外部；验证：`data-testid="result-actions"` 内仍恰好 3 个按钮。
- [x] 2.3 修改 `web/app/page.tsx`：增加 `intakeKey`，重置时 `clearWaitingTimer()`、`clearResult()`、`setIntakeKey(key => key + 1)`、`setView({ kind: "intake" })`；MUST NOT 调用 `clearSplashSeen()`；验证：`npm --prefix web run test:e2e -- e2e/reset.spec.ts e2e/no-chat-input.spec.ts` 通过。
- [x] 2.4 让「刷新即焚」成立：移除 `page.tsx` 挂载时的 `loadResult()` 恢复；挂载时调用 `clearResult()` 清除上一次页面会话遗留结果；保留 `saveResult()` 与重置/退出路径的清理；验证：新增 e2e「刷新后不恢复结果且 `mirror:last-result` 为 null」。
- [x] 2.5 清理 `web/lib/storage.ts` 中不再使用的 `loadResult`（若确认无引用）并更新 `web/e2e/no-chat-input.spec.ts`、`web/e2e/exit-screen.spec.ts` 的存储断言；验证：`npm --prefix web run typecheck` 通过。
- [x] 2.6 在 `globals.css` 增加 `.reset-control` 角落样式：小字号、低对比、下划线或纯文本按钮，不与主按钮竞争；移动端不遮挡表单；验证：结果页与输入页截图/DOM 断言可见。

## 3. 后端 `anchor_status=error`

- [x] 3.1 先写失败测试：扩展 `tests/test_anchor_index.py`，覆盖 CLI 抛错/超时 → `status="error"` 且保留 `used_keyword`、rerank 抛错 → `status="error"`、配额耗尽 → `no_match` 且 `used_keyword=null`、成功但全丢弃 → `no_match`；验证：`uv run pytest tests/test_anchor_index.py -q` 先 RED。
- [x] 3.2 修改 `src/mirror_api/anchor_index.py`：`AnchorStatus` 增加 `"error"`；CLI 与 rerank 的 `except` 分支返回 `status="error"`；配额与无关键词仍返回 `no_match`；日志仍不包含 stdout/stderr、关键词与正文；验证：`uv run pytest tests/test_anchor_index.py -q` 通过。
- [x] 3.3 修改 `src/mirror_api/schemas.py`：`OkResponse.anchor_status` 与 `AnchorRematchResponse.anchor_status` 的 `Literal` 增加 `"error"`，默认值保持 `"no_match"`；验证：`uv run pytest tests/test_contracts.py -q` 通过。
- [x] 3.4 补 API 透传测试：`/api/analyses` 在 CLI 异常时返回 200、`anchor_status="error"`、`anchor_indexes=[]`、事实/视角/行动字段完整；`/api/anchors/rematch` 同样透传 `error`；验证：`uv run pytest tests/test_api.py -q -k "anchor or rematch"` 通过。
- [x] 3.5 确认 rematch 2 次限制不因 `error` 改变：失败 rematch 仍计数，`unknown` 仍不计次；验证：`uv run pytest tests/test_rematch_limiter.py tests/test_api.py -q -k "rematch"` 通过。

## 4. 前端锚点四态与话题推荐

- [x] 4.1 先写失败测试：更新 `web/e2e/anchor-index.spec.ts`，覆盖 `no_match` 显示新主句、`anchor-topic-cta` 打开固定话题搜索 URL、`used_keyword` 非空时次级直搜使用该词、`used_keyword=null` 时无直搜、`error` 显示三行加粗文案且无错误码/红色/`role="alert"`/直搜、事实层与行动卡仍可见；验证：先 RED。
- [x] 4.2 在 `web/lib/anchorTags.ts` 增加 `ZHIHU_RELATIONSHIP_TOPIC_QUERY` 与 `zhihuRelationshipTopicUrl()`，复用 `zhihuSearchUrl`；新增/更新 `web/e2e/anchor-tags.spec.ts` 锁定编码 `https://www.zhihu.com/search?type=content&q=%E4%BA%B2%E5%AF%86%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A`；验证：`npm --prefix web run test:e2e -- e2e/anchor-tags.spec.ts` 通过。
- [x] 4.3 修改 `web/components/AnalysisResult.tsx`：按 `relationshipOpen → needs_relationship → error → indexes>0 → no_match` 顺序渲染；新增 `anchor-index-error` 与 `anchor-topic-cta`；直搜仅在 `no_match && used_keyword` 时出现且为次级样式；移除旧的 `fallbackMessage` 直搜主文案；验证：锚点 e2e 通过。
- [x] 4.4 在 `globals.css` 增加 `.anchor-topic-cta`、`.anchor-index-error`、`.anchor-index-empty` 的新样式；异常态使用普通文本色并加粗，直搜使用弱化下划线；验证：e2e 断言无红色警告类与错误码。
- [x] 4.5 保留「关系不对？修改」：`matched`、`no_match`、`error` 均可打开关系选择器并只 rematch；`needs_relationship` 仍显示「补充关系后再匹配」；验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 通过。
- [x] 4.6 更新 `web/lib/types.ts` 的 `AnchorStatus` 增加 `"error"`；旧结果缺失 `anchor_status` 时继续按 `no_match`；验证：`npm --prefix web run typecheck` 通过。

## 5. 隐私说明弹窗

- [x] 5.1 先写失败测试：新增 `web/e2e/privacy.spec.ts`，覆盖输入页底部「数据与隐私说明」可见、点击后 `role="dialog"` 打开、背景计算样式包含 `blur`、三条声明逐字匹配、底部仅一个「我知道了」按钮、关闭后已填内容不变且不触发分析、Escape 可关闭；验证：先 RED。
- [x] 5.2 新增 `web/components/PrivacyNotice.tsx`：触发器 `data-testid="privacy-open"`、弹窗 `role="dialog" aria-modal="true"`、三条固定声明、唯一关闭按钮 `data-testid="privacy-close"`；打开时聚焦关闭按钮，关闭后焦点回到触发器；验证：e2e 通过。
- [x] 5.3 在 `web/components/IntakeForm.tsx` 底部挂载 `PrivacyNotice`，位于常驻 `DisclaimerFooter` 之上；弹窗打开/关闭不卸载表单；验证：`facts` / `thoughts` 保持。
- [x] 5.4 在 `globals.css` 增加 `.privacy-trigger`、`.privacy-backdrop`、`.privacy-dialog`、`.privacy-list` 等样式：`backdrop-filter: blur(10px)`、纯色半透明遮罩、无装饰图标；`prefers-reduced-motion` 下无动画；验证：e2e 计算样式断言。
- [x] 5.5 打开弹窗时锁定 `body` 滚动，关闭时恢复；点击遮罩空白关闭；MUST NOT 出现第二个底部按钮；验证：e2e 与可访问性断言通过。

## 6. 文档与全量回归

- [x] 6.1 更新 `README.md`、`docs/anchors.md`、`docs/api.md`：三句时间轴与 4.5s 底线、重置入口与 `mirror:splash-seen` 保留、`anchor_status=error`、空态话题推荐、隐私弹窗、刷新即焚行为。
- [x] 6.2 更新 `docs/verification.md`：记录快/慢响应时间轴、最短 4.5s、重置存储证据、`anchor_status=error` 后端/前端证据、隐私弹窗断言；替换旧的 1.8s / 两句描述。
- [x] 6.3 后端回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api` 全部通过。
- [x] 6.4 前端回归：`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e` 全部通过。
- [x] 6.5 OpenSpec 校验：`openspec validate ux-polish-and-compliance --strict` 与 `openspec validate --all --strict` 通过；确认 4/4 artifacts 完整。

## Workflow follow-up

- [x] 实现完成并通过 review 后归档 `ux-polish-and-compliance`。
- [x] 归档前确认：三句时间轴与 4.5s 底线、重置保留 Splash、`anchor_status=error`、空态话题推荐、隐私弹窗、刷新即焚均有自动化覆盖。
- [x] 归档后确认主 spec 同时保留三个主出口、rematch 2 次限制、`no_match` / `error` 的差异与隐私说明。

# Tasks

## 1. 视觉令牌与排版（visual-stability）

- [x] 1.1 在 `web/app/globals.css` 的 `:root` 落地设计令牌：`--bg: #F7F6F3`、`--ink: #2D2D2D`、`--surface`、`--surface-muted`、`--muted`、`--line`、`--accent`、`--accent-soft`、`--warn`、`--warn-soft`、`--radius-sm: 3px`、`--radius-md: 6px`、`--font-body`、`--font-display`、`--leading-body: 1.8`、`--space-unit: 8px`、`--motion-highlight: 240ms`、`--motion-fade: 260ms`、`--ease-calm`；同时把卡片、输入、按钮统一为 ≤8px 小圆角并移除主卡片阴影；验证：`npm --prefix web run build` 通过，且页面主表面不再出现 `linear-gradient`/`radial-gradient`。
- [x] 1.2 调整排版：正文 `line-height: 1.8`、字号 16px、无衬线字体栈、颜色 `var(--ink)`；`h1` 使用衬线字体栈、字号 `clamp(28px, 3.4vw, 34px)`、行高 1.35；页面主区块垂直间距 ≥32px；验证：Playwright 读取 `body` 与 `h1` 的 computed style，断言行高比为 1.8、标题 `font-family` 含 `serif`。
- [x] 1.3 新增 `web/e2e/visual-tokens.spec.ts`，覆盖：`body` 背景计算值为 `rgb(247, 246, 243)`、正文颜色为 `rgb(45, 45, 45)`、主容器 `background-image` 不含渐变、卡片/输入/按钮圆角 ≤8px 且主卡片无阴影；验证：`npm --prefix web run test:e2e -- e2e/visual-tokens.spec.ts` 全部通过（对应验收证据 3：CSS 检查）。
- [x] 1.4 将事实高亮从「背景块」改为极简下划线/水波纹：`FactList` 行在 `data-highlighted="true"` 时渲染 `::after` 下划线，`transform: scaleX(0→1)`、`transform-origin: left`、时长 `var(--motion-highlight)`；`prefers-reduced-motion: reduce` 时取消过渡但保留下划线；验证：Playwright 读取 `::after` 的 `transition-duration` 在 0.2–0.3s，且页面无 `role="dialog"` 高亮弹窗。

## 2. 首页接纳文案（empathetic-reception）

- [x] 2.1 在 `web/components/IntakeForm.tsx` 主标题下方新增 `data-testid="hero-reception"` 区域，逐字渲染：「人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。」并使用次级样式（字号 17px、`var(--muted)`、最大宽度 62ch）；验证：`npm --prefix web run typecheck` 通过，页面可见该文案。
- [x] 2.2 新增 `web/e2e/hero-reception.spec.ts`：断言文案逐字一致、位于 `hero-reception`、计算字号小于 `h1`；扫描 `hero-reception` 文本不含「陪伴」「倾听」「树洞」「陪你」；同时断言常驻声明「这是一个关系分析工具，不是情感陪伴服务。」仍可见；验证：`npm --prefix web run test:e2e -- e2e/hero-reception.spec.ts` 通过（对应验收证据 1：DOM 断言）。

## 3. 提交后的情绪确认过渡态（empathetic-reception）

- [x] 3.1 安装 `framer-motion`，新建 `web/components/EmpathyTransition.tsx`：容器 `empathy-transition`、`role="status"`、`aria-live="polite"`；第 0.0–0.8 秒淡入 `empathy-line-1`「我看到了你的委屈。」，0.8–1.0 秒淡出；第 1.0–1.8 秒淡入 `empathy-line-2`「现在，让我们看看，除了你的推测，那些可观察的事实是什么。」；1.8 秒触发 `onComplete`；遮罩为 `var(--bg)` 纯色全屏，无 Spinner、无图标、无 emoji；验证：`npm --prefix web run typecheck` 与 `npm --prefix web run build` 通过。
- [x] 3.2 在 `web/app/page.tsx` 接入过渡态状态机：预检 `ok` 后立即并行发起 `/api/analyses` 并进入 `confirming`；响应在 1.8 秒前到达时缓存并等到 1.8 秒（第二句淡入完成）再切视图；1.8–2.0 秒之间到达则立即切换；超过 2.0 秒先显示 `data-testid="waiting-state"`「正在整理事实与推演…」；`stop_loss` 响应到达时立即切止损页；`crisis`/`needs_revision`/`empty_facts` 不进入过渡态；验证：`npm --prefix web run typecheck` 通过。
- [x] 3.3 新增 `web/e2e/empathy-transition.spec.ts`：记录点击时间戳，断言第 1 句先出现、第 2 句在后且第 1 句已隐藏、结果页在 ≥1450ms 后才出现、全程无 Spinner/`Loading` 字样；验证：`npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts` 通过（对应验收证据 2：1.5 秒以上且按顺序显示两句微文案）。
- [x] 3.4 在同一 spec 增加慢响应用例：将 `/api/analyses` 延迟 3 秒返回，断言 2.1 秒时两句情绪文案均已隐藏、`waiting-state` 可见、无 Spinner；响应到达后进入结果页；验证：慢响应用例通过。
- [x] 3.5 在 `EmpathyTransition` 中使用 `useReducedMotion`：为真时把淡入淡出时长设为 0，但保留 0.8 / 1.0 / 1.8 秒时间点；验证：Playwright 在 `reducedMotion: "reduce"` 上下文中仍能在 0.0s / 1.0s 看到两句文案（在 3.3 的 spec 中实现）。

## 4. 止损文案与操作（empathetic-reception）

- [x] 4.1 将 `src/mirror_api/sessions.py` 的 `STOP_LOSS_MESSAGE` 改为逐字文案：「我注意到，你围绕这件事分享了三次。作为一面镜子，我已经把能照出的东西都给你了。如果继续在这里分析，可能只是情绪的重复。现在，真正能改变这段关系的，是你把刚才那个问题问出口。」；同步更新 `tests/test_session.py` 与 `tests/test_api.py` 的逐字断言；验证：`uv run pytest tests/test_session.py tests/test_api.py -q` 通过。
- [x] 4.2 更新 `web/components/StopLossNotice.tsx` 的两个按钮为「把这个问题问出来（回顾行动卡）」与「暂时放下」，保持只有两个按钮；点击前者展示 `data-testid="previous-action"`，点击后者清空 `sessionStorage` 并回到输入页；验证：`npm --prefix web run typecheck` 通过。
- [x] 4.3 更新 `web/e2e/safety-stop.spec.ts`：模拟连续三次相同提交，断言止损文案逐字一致、`stop-loss-view` 内恰好两个按钮、点击「把这个问题问出来（回顾行动卡）」显示上一轮行动、点击「暂时放下」回到 `intake-form` 且 `mirror:last-result` 为 `null`；验证：`npm --prefix web run test:e2e -- e2e/safety-stop.spec.ts` 通过（对应验收证据 4：模拟连续三次提交）。
- [x] 4.4 在 `web/e2e/fixtures.ts` 增加新的 `stopLossResponse` 文案与按钮断言所需的夹具，删除旧文案引用，确保没有双重文案来源；验证：`npm --prefix web run test:e2e` 全部通过。

## 5. 文案边界、文档与全量回归

- [ ] 5.1 新增或扩展文案边界测试：扫描 `hero-reception`、`empathy-transition`、`stop-loss-view` 的可见文本，断言不含「陪伴」「倾听」「树洞」「陪你」；常驻声明作为豁免单独断言仍可见；验证：`npm --prefix web run test:e2e -- e2e/hero-reception.spec.ts e2e/safety-stop.spec.ts` 通过。
- [ ] 5.2 更新 `docs/api.md` 的止损示例文案为新的逐字文本；更新 `docs/verification.md`，新增四条验收证据：DOM 断言、1.5 秒过渡时序、CSS 令牌检查、三次相似提交止损模拟；验证：文档中的命令逐条可执行，且与实际测试命令一致。
- [ ] 5.3 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate ux-empathetic-mirror --strict` 全部通过；验证：记录每条命令的实际输出到 `docs/verification.md`。

## Workflow follow-up

- 先归档 `relationship-mirror-mvp`，再归档 `ux-empathetic-mirror`，避免止损文案在新旧主 spec 之间出现双版本。
- 归档后运行 `openspec validate ux-empathetic-mirror --strict` 并确认主 spec 中只保留新的止损文案与按钮要求。

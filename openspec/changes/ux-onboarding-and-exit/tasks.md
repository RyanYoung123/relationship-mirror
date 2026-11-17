# Tasks

## 1. 开屏 SplashScreen

- [x] 1.1 新建 `web/components/SplashScreen.tsx`：全屏遮罩，0.0–0.5s 淡入 `splash-logo`「照见 MIRROR」，0.8–1.5s 淡入 `splash-copy`「人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。」，2.0s 起淡出 `splash-overlay` 且 `pointer-events: none`，2.4s 卸载；无按钮、无复杂动画；`prefers-reduced-motion` 下取消淡入淡出但保留时间点；验证：`npm --prefix web run typecheck` 通过。
- [x] 1.2 在 `web/app/page.tsx` 或根布局挂载 SplashScreen：首次进入且 `sessionStorage` 无 `mirror:splash-seen` 时播放并立即写入该键；同会话刷新不重复；表单始终可编辑；验证：`npm --prefix web run build` 通过，手动刷新两次只播放一次。
- [x] 1.3 新增 `web/e2e/base.ts`：导出一个在 `beforeEach` 中通过 `page.addInitScript` 写入 `mirror:splash-seen=1` 的 `test`；把既有 e2e spec 的 `test` 改为从 `./base` 导入，避免普通用例被 Splash 阻塞；验证：`npm --prefix web run test:e2e` 全部通过。
- [ ] 1.4 新增 `web/e2e/splash.spec.ts`（使用原始 `@playwright/test`）：断言 Splash 首次可见、`splash-logo`/`splash-copy` 按时间出现、2.0s 后表单可交互、`mirror:splash-seen` 被写入；刷新后不再出现 Splash；验证：`npm --prefix web run test:e2e -- e2e/splash.spec.ts` 通过。

## 2. 关系基调与赠言池

- [ ] 2.1 新建 `web/lib/tone.ts`：导出 `ToneType = "social" | "romantic" | "family" | "general"` 与 `inferToneType(result)`；从 `facts[].fact`、`perspectives[].text`、`scene_tags` 按 social → romantic → family → general 的优先级匹配；不调用 LLM、不改后端契约；验证：`npm --prefix web run typecheck` 通过。
- [ ] 2.2 新建 `web/lib/farewells.ts`：为 social / romantic / family / general 各提供至少 4 句一至两句的静态赠言，并提供至少 4 条心理学贴士/沟通技巧；实现 `pickFarewell(tone, random = Math.random)`，从“对应池 + general 池”并集抽取，`general` 只从 general 池抽取；验证：`npm --prefix web run typecheck` 通过。
- [ ] 2.3 新增 `web/e2e/tone.spec.ts`（Node 侧纯函数测试）：断言职场/同事/抢功 → social，冷暴力/伴侣 → romantic，父母/家人 → family，无关键词 → general；`pickFarewell` 结果属于对应池与 general 池的并集；验证：`npm --prefix web run test:e2e -- e2e/tone.spec.ts` 通过。

## 3. 退场 ExitScreen

- [ ] 3.1 新建 `web/components/ExitScreen.tsx`：接收 `toneType` 与 `onClose`；进入时抽一句赠言并以约 1.2s 极慢淡入；页面只保留 `exit-close`「我已准备好，去面对现实」与底部 `exit-easter-egg`「如果你觉得现在有些沉重，可以点这里」；无输入控件、无其他导航；验证：`npm --prefix web run typecheck` 通过。
- [ ] 3.2 实现隐藏彩蛋：点击 `exit-easter-egg` 后在赠言下方淡入 `exit-tip` 一条静态贴士，入口文字隐藏或变为已展开状态；不跳转、不长篇；验证：`npm --prefix web run test:e2e -- e2e/exit-screen.spec.ts` 通过。
- [ ] 3.3 实现关闭流程：点击 `exit-close` 后显示 `exit-whiteout` 白色遮罩并约 0.4s 淡出，随后调用 `onClose()`；`onClose` 清空 `mirror:last-result` 与 `mirror:splash-seen`，回到输入页；验证：e2e 断言白色遮罩、输入页与 sessionStorage 清空。

## 4. 接入「回到现实」与既有测试

- [ ] 4.1 在 `web/app/page.tsx` 增加 `View.exit`（含 `toneType`）；`ResultActions` 的 `onReturn` 改为 `setView({kind:"exit", toneType: inferToneType(view.data)})`，不在点击时立即清空存储；渲染 `<ExitScreen toneType={...} onClose={...} />`；验证：`npm --prefix web run typecheck` 通过。
- [ ] 4.2 更新 `web/e2e/no-chat-input.spec.ts` 与 `web/e2e/happy-path.spec.ts`：点击「回到现实」后先断言 `exit-screen`，再点击「我已准备好，去面对现实」，等待白色淡出后断言 `intake-form` 且 `mirror:last-result` 为 null；验证：两个 spec 通过。
- [ ] 4.3 新增 `web/e2e/exit-screen.spec.ts`：用包含「同事抢了项目功劳」的 `okResponse` 进入结果页，点击「回到现实」→ 断言 `social`/general 赠言属于对应池、只有主按钮与彩蛋入口；点击彩蛋断言贴士出现、入口隐藏且无路由跳转；点击主按钮断言白色遮罩、回到输入页、存储清空；验证：`npm --prefix web run test:e2e -- e2e/exit-screen.spec.ts` 通过。

## 5. 文档与全量回归

- [ ] 5.1 更新 `README.md` 的演示流程，说明首访 Splash 与「回到现实」后的 ExitScreen；更新 `docs/verification.md`，新增开屏时间轴、会话内不重复、基调赠言、彩蛋、关闭清空五项证据及实际输出；验证：文档命令可执行，文案与实现一致。
- [ ] 5.2 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate ux-onboarding-and-exit --strict` 全部通过；验证：记录每条命令的实际输出。

## Workflow follow-up

- 实现完成并通过 review 后，归档 `ux-onboarding-and-exit`。
- 归档后确认主 spec 中同时保留「结果页三个出口」与「回到现实经过 ExitScreen」两条要求，不产生冲突。

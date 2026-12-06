# Tasks

## 1. 全局设计令牌、字体系统与动效

- [x] 1.1 先写失败测试：扩展 `web/e2e/visual-tokens.spec.ts`，断言标题含 `serif`、事实 ID/计数含 `--font-mono`、正文行高 ≥ 1.8、底部 padding ≥ 40px、UI 动效 0.3–0.4s 且不使用 `linear`/`bounce`；验证：`npm --prefix web run test:e2e -- e2e/visual-tokens.spec.ts` 先 RED。
- [x] 1.2 在 `web/app/globals.css` 增补 `--font-mono`、`--motion-ui` 与 `ease-out/ease-in-out` 动效令牌，保留正文 1.8 行高和事实高亮 240ms；验证：`npm --prefix web run test:e2e -- e2e/visual-tokens.spec.ts` 通过。
- [x] 1.3 在 `README.md` 的演示流程排版说明中记录本地字体回退、350ms UI 动效和 ≥40px 底部留白；验证：与工作区 CSS 令牌一致。

## 2. 输入区：双框区分、占位文案与字数反馈

- [x] 2.1 先写失败测试：扩展 `web/e2e/intake.spec.ts`，断言两个 placeholder 原文、事实硬朗/想法柔和视觉类名、字数 `0/2000` 的显示/更新，以及达到 1500 字符时出现「请尽量简短」且不弹窗；验证：`npm --prefix web run test:e2e -- e2e/intake.spec.ts` 先 RED。
- [x] 2.2 修改 `web/components/IntakeForm.tsx`：新增字数展示、阈值提示、字段容器及标题小标记，保持 `maxLength=2000`、现有校验与提交内容不变；验证：相同 e2e 通过。
- [x] 2.3 在 `globals.css` 增加字段容器、标题标记、右下等宽计数和事实/想法视觉差异；窄屏不遮字，计数不使用颜色承载唯一语义；验证：输入区 e2e 通过。
- [x] 2.4 更新 `docs/verification.md` 的输入区验收记录，写明 2000 上限与 1500 轻提示，明确不改成 300 字硬限制；验证：与实现阈值一致。

## 3. 结果区：证据 Chip 与无据视觉降级

- [x] 3.1 先写失败测试：扩展 `web/e2e/perspective-interactions.spec.ts` 和结果页测试，断言事实 Chip 的浅灰背景/等宽字体/可读括号装饰，以及无据条目的虚线边框、透明度 ≤ 0.7、灰色 `(?)` 提示，且无红色或 `role="alert"`；验证：先 RED。
- [x] 3.2 修改 `web/components/FactList.tsx`：渲染可换行证据 Chip，保留事实 ID、事实文本、`fact-row-*` 定位与 `data-highlighted`；验证：既有高亮测试不回归。
- [x] 3.3 修改 `web/components/PerspectiveCard.tsx`：添加 `is-unsupported` 类与 `(?)` 装饰图标，保留原生 `details/summary`、默认折叠、边界声明和低置信度逻辑；验证：无据测试通过。
- [x] 3.4 在 `globals.css` 增加 `.fact-chip`、括号、ID 和 `.is-unsupported` 样式，保证主卡片不加阴影且不使用红色；更新 `docs/verification.md` 的证据呈现记录。

## 4. 结果区：证据与解读的 SVG 动态连线

- [x] 4.1 先写失败测试：新增或扩展 `web/e2e/perspective-interactions.spec.ts`，点击含两条证据的解读后断言两条 SVG path、path 仅装饰、未产生 dialog，未引用事实仍无高亮/连线；调整 viewport 后断言重算且不遮挡正文；验证：先 RED。
- [x] 4.2 新增 `web/components/EvidenceConnection.tsx`：按容器本地坐标绘制曲线，使用 framer-motion `pathLength`，支持多条证据、找不到目标时清空；在 `AnalysisResult.tsx` 挂载并保持原 `highlightedIds` 逻辑；验证：连线 e2e 通过。
- [x] 4.3 用 ResizeObserver/resize 监听维护重绘，CSS 设置 `pointer-events: none`、细线低透明度和绝对定位；`prefers-reduced-motion` 直接显示静态连线；验证：响应式和 reduced-motion 测试通过。
- [x] 4.4 更新 `docs/verification.md` 的动态连线记录，说明 ID/下划线仍是主语义，SVG 只是辅助可视化；验证：与设计说明一致。

## 5. 锚点面板：档案抽屉、外链箭头与空态插画

- [x] 5.1 先写失败测试：扩展 `web/e2e/anchor-index.spec.ts`，断言抽屉 0.3–0.4s 滑入、背景 blur、轻微阴影、按钮外链箭头、Escape 关闭；空态展示 `aria-hidden` 的望远镜 SVG 且不出现人物/机器人；验证：先 RED。
- [x] 5.2 修改 `web/components/AnchorIndexPanel.tsx`：在既有唯一出口后添加装饰外链箭头，不改变 `window.open` 行为；新增望远镜线稿并在 `AnalysisResult` 的 `no_match` 中展示，不放进 `error` 或 `needs_relationship`；验证：锚点 e2e 通过。
- [x] 5.3 在 `globals.css` 为右侧抽屉添加过渡、blur、少量阴影与窄屏底部抽屉适配，关闭/打开不使用位移式大幅动画；主卡片继续无阴影；验证：抽屉测试通过。
- [x] 5.4 更新 `README.md` 与 `docs/anchors.md` 的面板视觉、外链和空态插画说明；更新 `docs/verification.md` 的实测证据。

## 6. 集成与全量回归

- [x] 6.1 执行 `npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`，全部通过；记录实际输出到 `docs/verification.md`。
- [x] 6.2 执行 `uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`，确保 UI 改动没有影响后端契约，记录实际输出。
- [x] 6.3 执行 `openspec validate ui-ux-polish-and-aesthetic --strict` 与 `openspec validate --all --strict`，确认规划完整。
- [x] 6.4 在 `docs/verification.md` 汇总本次排版、输入区、证据连线、锚点抽屉与空态插画验收证据，并将变更留待 review 后归档。

## Workflow follow-up

- 实现完成并通过 review 后归档 `ui-ux-polish-and-aesthetic`。
- 归档前确认占位文案/字符计数、证据 Chip、动态连线、无据降级、抽屉与空态插画均有 Playwright 覆盖。
- 归档后确认主 spec 保留 1.8 行高、主卡片无阴影和事实高亮 200–300ms 的既有约束。

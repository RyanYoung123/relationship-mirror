# Proposal: 开屏缓冲与临别退场（ux-onboarding-and-exit）

## Why

当前产品在视觉上已经开始“降温”，但两个关键时刻仍然生硬：用户打开页面时直接面对表单，缺少进入状态；点击「回到现实」后又瞬间被推回输入页，像是被系统关闭，而不是一次有分寸的结束。这个变更只补这两段仪式感，不改变分析能力，也不把产品变成陪伴或聊天。

## What Changes

- 新增首访全屏 SplashScreen：
  - 0.0–0.5s 居中淡入文字 Logo 与「照见 MIRROR」；
  - 0.8–1.5s 在主理念文案下方淡入指定句子；
  - 2.0s 整页遮罩淡出，露出输入表单；
  - 无按钮、无复杂动画；同一会话内用 `sessionStorage` 记录，刷新不重复播放。
- 新增「回到现实」后的 ExitScreen：
  - 根据本次分析的关系基调（`social` / `romantic` / `family` / `general`）从静态文案池随机抽取一句短赠言；
  - 赠言极慢淡入，页面只保留「我已准备好，去面对现实」与底部彩蛋入口；
  - 点击彩蛋入口后，平滑淡入一条心理学贴士或沟通技巧，入口文字隐藏或改变状态；
  - 点击主按钮后立即清空本地状态，淡出至纯白，再回到输入页。
- 新增确定性的关系基调判定：
  - 从前端已有的分析结果（事实、视角文本、场景标签）按关键词映射，不新增 LLM 调用；
  - 职场/同事/抢功 → `social`；伴侣/冷暴力/已读不回 → `romantic`；父母/家人 → `family`；其余 → `general`。
- 赠言与贴士全部为静态文案，不生成、不推荐电影、不写长篇名言。

## Capabilities

### New Capabilities

- `onboarding-splash`: 首访开屏的时间轴、纯文字品牌呈现、会话内不重复播放与无交互约束。
- `exit-ritual`: 关系基调判定、场景匹配的静态赠言池、隐藏彩蛋、退场淡出与本地状态清空。

### Modified Capabilities

（无。现有 `action-and-exit` 只规定结果页存在三个出口，未规定「回到现实」点击后的过渡；本变更以新能力承载退场行为，不修改既有按钮数量与无自由输入约束。）

## Impact

- 前端：`web/app/page.tsx`（新增 `splash` / `exit` 视图状态）、`web/app/layout.tsx` 或根布局（Splash 挂载）、新增 `SplashScreen.tsx` / `ExitScreen.tsx`、`web/lib/tone.ts`、`web/lib/farewells.ts`、`web/app/globals.css`、`web/components/ResultActions.tsx`（`回到现实` 触发 ExitScreen）。
- 测试：新增 `web/e2e/splash.spec.ts`、`web/e2e/exit-screen.spec.ts`；新增共享 e2e fixture 在普通用例中跳过 Splash；更新 `no-chat-input.spec.ts`、`happy-path.spec.ts` 等对「回到现实」的断言。
- 文档：`docs/verification.md` 增加开屏与退场验收证据；`README.md` 的演示流程补充这两段。
- 依赖：不新增依赖；淡入使用现有 `framer-motion` 或 CSS opacity。
- 不改变后端 API、数据模型、分析流水线、危机短路或锚点授权规则。
- 兼容性：`回到现实` 不再立即回到输入页，而是先经过 ExitScreen；这是有意的交互变更，需要同步更新现有 e2e。

## Out of Scope

- 不做复杂动画、粒子、视频、声音或可点击的 Splash 操作。
- 不在 ExitScreen 推荐电影、书单或长篇名言。
- 不强制用户停留，不增加分享、评分或聊天入口。
- 不根据 LLM 生成赠言或贴士。
- 不改动「补充信息」「再看一遍」的行为。

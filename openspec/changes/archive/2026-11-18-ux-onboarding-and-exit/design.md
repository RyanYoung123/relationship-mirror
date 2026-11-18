# Design: 开屏缓冲与临别退场

## Context

见 `proposal.md`。当前前端 `web/app/page.tsx` 用视图状态机管理 intake / confirming / result / safety / stop_loss / error；「回到现实」在 `ResultActions` 中直接清空 `sessionStorage` 并回到 intake。Splash 目前不存在，页面首次加载直接露出表单。

本设计只改前端：不新增后端字段、不增加 LLM 调用；关系基调由现有分析结果在前端确定性推断。

## Goals / Non-Goals

**Goals:**

- 首访 2 秒纯文字开屏，时间轴可测，同一会话不重复。
- 「回到现实」后进入短赠言 ExitScreen，基调匹配、文案来自静态池、可展开一条彩蛋贴士，关闭时清空状态并白色淡出。
- 不改变三出口、无自由输入、危机短路与锚点授权规则。
- e2e 可控：普通用例跳过 Splash，Splash/Exit 用例单独验证。

**Non-Goals:**

- 不做图片/视频/声音 Logo，不做粒子、弹跳或复杂时间轴。
- 不新增后端 tone 字段或第四次 LLM 调用。
- 不做路由跳转、分享、评分或聊天入口。
- 不推荐电影、书单或长篇名言。

## Decisions

### 1. Splash 是根布局上的全屏遮罩，不参与视图状态机

新增 `web/components/SplashScreen.tsx`，在 `app/layout.tsx` 或 `page.tsx` 的根节点渲染。它只负责视觉与计时，不改变 `View` 状态；表单始终在遮罩背后，遮罩淡出后即可编辑。

会话键：`mirror:splash-seen`。

| 时间 | 行为 |
| --- | --- |
| 0.0s | 遮罩出现，`照见 MIRROR` 开始淡入，`sessionStorage.setItem("mirror:splash-seen", "1")` |
| 0.5s | Logo/品牌完全可见 |
| 0.8s | 主理念文案开始淡入 |
| 1.5s | 主理念文案完全可见 |
| 2.0s | 遮罩开始淡出，同时 `pointer-events: none`，表单可交互 |
| 2.4s | 遮罩卸载 |

**为什么先写 sessionStorage：** 用户若在 2 秒内刷新，不应再次看完整开屏；写入时机取“开始播放”而不是“播放结束”。

**为什么不用 inline blocking script：** MVP 接受首帧表单闪现；用 `useEffect` 读取 sessionStorage 已足够，避免在布局里引入内联脚本与 CSP 复杂度。

### 2. 关系基调由前端纯函数推断

新增 `web/lib/tone.ts`：

```ts
export type ToneType = "social" | "romantic" | "family" | "general";
export function inferToneType(result: OkResponse): ToneType
```

关键词优先级（从高到低）：

1. `social`：同事、职场、领导、老板、项目、抢功、客户、合作
2. `romantic`：伴侣、男朋友、女朋友、老公、老婆、恋爱、冷暴力、已读不回、暧昧、分手
3. `family`：父母、妈妈、爸爸、家人、亲戚、家里
4. `general`：其余

匹配文本来自 `facts[].fact`、`perspectives[].text` 与 `scene_tags`。同一文本命中多个时按上述顺序取第一个；无命中为 `general`。不调用 LLM，不新增 API 字段。

**备选方案：** 后端返回 `tone_type`。放弃原因：会改动契约与流水线，且这个分类只服务于一段赠言，前端规则足够。

### 3. 赠言与贴士全部静态，随机可注入

新增 `web/lib/farewells.ts`，按基调维护短句池（每池至少 4 句）与贴士池（至少 4 条）：

- `social`：例如「把该说的话说清楚，剩下的交给时间。」
- `romantic`：例如「先照顾好自己的感受，再决定要不要继续解释。」
- `family`：例如「边界不是推开家人，而是让彼此知道怎么靠近。」
- `general`：例如「你已经把事实和推测分开了，这就是往前走的一步。」

`pickFarewell(tone, random = Math.random)` 从“对应基调池 + general 池”的并集随机抽取；`tone === "general"` 时只从 general 池抽取。测试断言结果属于并集，不绑定具体随机结果。

赠言用 `framer-motion` 的 `opacity` 0→1、约 1.2 秒、`--ease-calm`；`prefers-reduced-motion` 下瞬时显示。

### 4. ExitScreen 的视图与关闭流程

`page.tsx` 增加：

```ts
| { kind: "exit"; toneType: ToneType }
```

结果页 `ResultActions` 的 `onReturn` 改为：

```ts
setView({ kind: "exit", toneType: inferToneType(view.data) });
```

不在此刻清空存储；由 ExitScreen 关闭时统一清理。

ExitScreen 状态：

1. `farewell`：进入时抽一句，淡入。
2. `tipVisible`：点击底部彩蛋后设为 true，贴士淡入，入口文字隐藏。
3. `closing`：点击「我已准备好，去面对现实」后设为 true，白色遮罩淡入（约 400ms）。
4. 白色遮罩完成后调用 `onClose()`：清除 `mirror:last-result` 与 `mirror:splash-seen`，`setView({kind:"intake"})`。

页面只保留一个主按钮与底部彩蛋入口；无输入控件、无其他导航。

### 5. 现有 e2e 的 Splash 隔离

Splash 会给所有 `page.goto("/")` 增加约 2 秒遮罩。为避免 36+ 个既有用例变慢或点击被遮罩拦截：

- 新增 `web/e2e/base.ts`，导出一个 `test`，在 `beforeEach` 中通过 `page.addInitScript` 设置 `mirror:splash-seen=1`。
- 既有 spec 把 `import { test, expect } from "@playwright/test"` 改为从 `./base` 导入 `test`。
- `splash.spec.ts` 使用原始 `@playwright/test` 的 `test`，并清空 sessionStorage，专门验证开屏。

**为什么不用 `navigator.webdriver` 判断：** 那会把测试逻辑写进产品代码；用测试侧 fixture 更干净。

### 6. 退场对既有测试的影响

`no-chat-input.spec.ts` 与 `happy-path.spec.ts` 原来点击「回到现实」后立即断言 `intake-form`。现在改为：

1. 点击「回到现实」→ 断言 `exit-screen` 可见；
2. 点击「我已准备好，去面对现实」→ 等待白色淡出 → 断言 `intake-form` 可见、`mirror:last-result` 为 null。

## UI 交互规范

### 文案清单

| 位置 | 逐字文案 |
| --- | --- |
| Splash 品牌 | `照见 MIRROR` |
| Splash 主理念 | `人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。` |
| Exit 主按钮 | `我已准备好，去面对现实` |
| Exit 彩蛋入口 | `如果你觉得现在有些沉重，可以点这里`（方括号仅作引用标记，不显示） |
| Exit 贴士 | 从静态贴士池随机一条，一至两句 |

### 时间轴与断言

| 断言 | 期望 |
| --- | --- |
| Splash 可见 | 页面加载后 ≤100ms |
| 品牌可见 | 0.5s 后 |
| 主理念可见 | 0.8s 开始，1.5s 后完全可见 |
| 遮罩开始淡出 | 点击后约 2.0s |
| 表单可交互 | 2.0s 后（遮罩 `pointer-events: none`） |
| Exit 赠言淡入 | 进入后 ≤1.5s 完全可见 |
| 彩蛋贴士 | 点击后 ≤0.6s 可见，入口隐藏 |
| 白色淡出 | 主按钮点击后约 0.4s 完成 |

### 测试钩子

| `data-testid` | 位置 |
| --- | --- |
| `splash-screen` | Splash 根节点 |
| `splash-logo` / `splash-copy` | 品牌与主理念 |
| `splash-overlay` | 可淡出的遮罩层 |
| `exit-screen` | ExitScreen 根节点 |
| `exit-farewell` | 赠言 |
| `exit-easter-egg` | 彩蛋入口 |
| `exit-tip` | 展开后的贴士 |
| `exit-close` | 主按钮 |
| `exit-whiteout` | 关闭时的白色遮罩 |

### 可访问性

- Splash 不抢焦点，不设置 `role="dialog"`；遮罩淡出后 `aria-hidden="true"` 并卸载。
- ExitScreen `aria-live="polite"`；主按钮可键盘操作；赠言与贴士为文本节点。
- `prefers-reduced-motion: reduce` 下取消淡入淡出，但保留文案出现与页面切换的时间点。
- 不在 Splash 或 ExitScreen 中出现可输入的 text input / textarea。

## Risks / Trade-offs

- [首访增加 2 秒等待] → 只在没有 `mirror:splash-seen` 时播放；同一会话刷新不重复。
- [首帧表单闪现] → 接受 MVP 级瑕疵；后续可用根布局内联脚本消除。
- [基调误判] → 关键词规则简单可测；误判只影响赠言池，不影响分析结果。
- [随机导致测试不稳定] → 测试断言“属于对应池 + general 池”，不绑定具体句子；`pickFarewell` 支持注入 random。
- [既有 e2e 被 Splash 阻塞] → 统一 `e2e/base.ts` 设置跳过键；Splash 用例单独使用原始 test。
- [关闭时清空 splash 键导致下次刷新重播] → 这是“清空所有本地状态”的预期结果；同一页面不会立即重播。
- [赠言变成说教或长文] → 每池限制一至两句，代码评审与测试检查长度。

## Migration Plan

1. 先加 Splash 与 `e2e/base.ts`，确保既有 e2e 仍通过。
2. 加 `tone.ts` / `farewells.ts` 与 ExitScreen，再接入 `回到现实`。
3. 更新受影响的 e2e，新增 splash/exit 用例。
4. 更新 README 与 `docs/verification.md`。
5. 回滚：删除两个组件与 tone/farewell 文件，把 `onReturn` 恢复为清空并回 intake；无后端或数据迁移。

## Open Questions

无。Splash 的 2.0 秒淡出、Exit 的静态池与基调优先级均已确定。

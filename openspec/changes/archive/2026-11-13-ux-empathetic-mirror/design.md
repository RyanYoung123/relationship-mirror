# Design: 情感接纳层（ux-empathetic-mirror）

## Context

见 `proposal.md`。当前前端已有五个视图（intake / analyzing / result / safety / stop_loss / error），视觉令牌集中在 `web/app/globals.css`，止损文案由后端 `src/mirror_api/sessions.py` 的 `STOP_LOSS_MESSAGE` 提供，前端直接渲染。

本设计要解决三个工程问题：一是把「情绪确认」做成可测试的时间轴，而不是随机动画；二是在不改变 API 契约的前提下替换止损文案与按钮；三是把「稳定感」落到可断言的 CSS 令牌上。

## Goals / Non-Goals

**Goals:**

- 首页接纳文案、过渡态文案、止损文案与按钮标签逐字可测。
- 过渡态时间轴确定：最早 1.5 秒、最晚 2.0 秒结束情绪文案，永不出现 Spinner。
- 视觉令牌可被 Playwright 读取并断言（背景色、行高、字体族、高亮过渡时长）。
- 所有改动不新增依赖、不改变 API 字段、不增加任何聊天入口。

**Non-Goals:**

- 不做页面转场系统、不做主题切换。
- 不为其他动效引入动画库；`framer-motion` 仅用于本过渡态的两段透明度过渡。
- 不改变危机短路的文案、热线和「无分析内容」约束。
- 不改变事实/解读/行动的数据结构。
- 不为「好看」引入外部字体网络请求；使用系统中文字体栈。

## Decisions

### 1. 过渡态只在预检通过后启动

提交时先调用 `/api/intake/validate`：

- `needs_revision` / `empty_facts`：立即回到输入页并显示提示，**不播情绪确认**。否则用户会先被「我看到了你的委屈」接住，再被指出「你写的是推断」，语气自相矛盾。
- `crisis`：立即进入安全页，**不播情绪确认**。危机场景需要最短路径，不能为了仪式感延迟。
- `ok`：进入情绪确认过渡态，同时立即发起 `/api/analyses`。

**备选方案：** 点击即播放过渡、与预检并行。放弃原因：错误与危机路径会被情绪文案污染，且会拖慢纠错。

### 2. 情绪确认的时间轴：1.5 秒下限、2.0 秒上限

接口请求与动画并行启动，不串行等待。

| 时间 | 状态 | 可见内容 |
| --- | --- | --- |
| 0.0s | `confirming` | 第 1 句「我看到了你的委屈。」开始淡入，0.8s 完成 |
| 0.8s | `confirming` | 第 1 句开始淡出，1.0s 前消失 |
| 1.0s | `confirming` | 第 2 句开始淡入 |
| 1.5s | `confirming` → 结果 | 若响应已到，允许进入结果；否则继续 |
| 1.8s | `confirming` | 第 2 句完成淡入，触发 `onComplete` |
| 2.0s | `waiting` | 两句情绪文案全部隐藏，显示中性等待文案 |

- 响应在 1.5 秒前到达：缓存结果，等到 1.5 秒再切视图，满足「至少 1.5 秒」。
- 响应在 1.5–2.0 秒到达：立即切视图。
- 响应超过 2.0 秒：先进入 `waiting`，不再显示情绪文案；响应到达后再切视图。
- 止损响应（`stop_loss`）例外：一旦到达立即切止损页，不再等待 1.5 秒。对「已经分析三次」的人继续播放安抚文案是不得体的。

**为什么不是固定 sleep 2 秒：** 慢模型下会把等待拉长；固定 1.5 秒又会吞掉快响应。上下限 + 并行请求是唯一同时满足体验与验收的方案。

### 3. 中性等待态不使用 Spinner

`waiting` 只显示一行静态文字「正在整理事实与推演…」，配一个低对比度的静态分隔线；没有旋转、脉冲、跳跃或进度百分比。这样既避免「Loading...」，也不承诺无法估算的进度。

### 3.1 过渡态用 `framer-motion`，遮罩为纯色

第 1 句在 0.0–0.8s 淡入，0.8–1.0s 淡出；第 2 句在 1.0–1.8s 淡入；1.8s 触发 `onComplete`。组件用 `AnimatePresence` 承载退出动画，`useReducedMotion` 为真时把淡入淡出时长设为 0，但保留 0.8s / 1.0s / 1.8s 的时间点。

遮罩使用 `position: fixed; inset: 0; background: var(--bg)` 的**纯色**背景，不使用半透明、模糊或渐变；不渲染 Spinner、图标或任何角色图形。

**备选方案：** 纯 CSS `@keyframes` + `animationend`。放弃原因：用户明确要求 `framer-motion`，且 `AnimatePresence` 的退出时序比手写 keyframes 更可控。

### 4. 视觉令牌：暖灰 + 低饱和墨绿 + 衬线标题

在 `globals.css` 的 `:root` 固化以下令牌（测试直接读取计算值）：

| Token | Value | 用途 |
| --- | --- | --- |
| `--bg` | `#F7F6F3` | 页面背景 |
| `--surface` | `#FFFFFF` | 卡片 |
| `--surface-muted` | `#F1EFEA` | 次级区块 |
| `--ink` | `#2D2D2D` | 正文 |
| `--muted` | `#63685F` | 次级文本 |
| `--line` | `#DAD6CC` | 分隔线 |
| `--accent` | `#3E5C50` | 主操作 / 证据下划线 |
| `--accent-soft` | `#E7EFEA` | 克制的强调底色 |
| `--warn` | `#7A5A44` | 提示（低饱和棕，不用亮橙） |
| `--warn-soft` | `#F3ECE4` | 提示底色 |
| `--radius-sm` | `3px` | 标签、输入 |
| `--radius-md` | `6px` | 卡片、面板 |
| `--font-body` | `"Source Han Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif` | 正文 |
| `--font-display` | `"Noto Serif SC", "Songti SC", "STSong", Georgia, serif` | 标题 |
| `--leading-body` | `1.8` | 正文行高 |
| `--space-unit` | `8px` | 间距基数 |
| `--motion-highlight` | `240ms` | 证据高亮 |
| `--motion-fade` | `260ms` | 文案淡入淡出 |
| `--ease-calm` | `cubic-bezier(0.22, 0.61, 0.36, 1)` | 平缓缓动 |

约束：背景与主表面不得出现 `linear-gradient` / `radial-gradient`；不使用机器人、笑脸、卡通角色图像；不使用亮橙/亮粉作为大面积主色；卡片、面板与输入圆角 ≤8px，按钮不得为胶囊形，主卡片不使用装饰性阴影。

### 5. 排版与留白

- `body`：`font-size: 16px`、`line-height: 1.8`、`font-family: var(--font-body)`、`color: var(--ink)`。
- `h1`：`font-family: var(--font-display)`、`font-size: clamp(28px, 3.4vw, 34px)`、`line-height: 1.35`。
- `hero-reception`：`font-size: 17px`、`color: var(--muted)`、最大宽度 `62ch`。
- 页面主区块垂直间距 `32px`（≥24px）；卡片内边距 `24px`。
- 形状：卡片 `--radius-md`（6px）、输入与标签 `--radius-sm`（3px）、按钮 4px；主卡片只保留 1px 边框，不使用重阴影。

标题使用衬线体、正文使用无衬线体，是「人文但不矫饰」的最低成本实现，也避免引入外部字体请求。

### 6. 证据高亮：极简下划线，不用弹窗

`FactList` 的事实行在 `data-highlighted="true"` 时，通过 `::after` 绘制 2px 下划线：

- `transform: scaleX(0)` → `scaleX(1)`，`transform-origin: left`；
- 时长 `var(--motion-highlight)`（240ms），`var(--ease-calm)`；
- 同时叠加极淡的 `--accent-soft` 背景，但不改变边框与布局；
- `@media (prefers-reduced-motion: reduce)` 下取消 transform 过渡，直接显示下划线。

不新增 dialog、toast 或任何覆盖层；现有 `AnchorDrawer` 是锚点面板，不参与证据高亮。

### 7. 止损文案与按钮

后端 `STOP_LOSS_MESSAGE` 改为规格中的逐字文案，前端 `StopLossNotice` 两个按钮改为：

- `把这个问题问出来（回顾行动卡）`：点击后在页面内显示上一轮 `previous_action`，不跳转、不打开新输入框。
- `暂时放下`：清空 `sessionStorage` 并回到输入页。

按钮仍只有两个，容器仍是 `data-testid="stop-loss-view"`。前端不硬编码文案，继续渲染后端返回的 `message`；按钮标签属于前端常量。

### 8. 文案边界

- 禁止在接纳区与过渡态使用「陪伴 / 倾听 / 树洞 / 陪你」。
- 常驻声明「这是一个关系分析工具，不是情感陪伴服务。」保留；它是否定式边界声明，敏感词断言只作用于 `hero-reception` 与过渡态容器。
- 不使用 emoji、感叹号堆叠、第一人称亲密称呼（「宝贝」「亲爱的」）。

## UI 交互规范

### 视图状态机

```
intake --submit--> preflight
preflight --ok--> confirming --(>=1.5s 且响应就绪)--> result | stop_loss | safety | error
preflight --needs_revision/empty_facts--> intake(notice)
preflight --crisis--> safety
confirming --(>=2.0s 且无响应)--> waiting --响应--> result | stop_loss | safety | error
confirming --stop_loss 响应--> stop_loss（立即）
error --重试--> confirming
```

### 时间轴与可测断言

| 断言 | 期望 |
| --- | --- |
| 点击后 `empathy-transition` 出现 | ≤ 100ms |
| 第 1 句可见 | 0–1000ms |
| 第 2 句可见 | 1000ms 之后，且第 1 句已隐藏 |
| 结果页出现 | 点击后 ≥ 1450ms（容许 50ms 定时器误差） |
| 情绪文案消失 | 点击后 ≤ 2100ms |
| Spinner / `Loading` | 任意时刻数量为 0 |

### 测试钩子

| `data-testid` / 属性 | 位置 |
| --- | --- |
| `hero-reception` | 首页主标题下方的接纳文案 |
| `empathy-transition` | 过渡态根节点（`aria-live="polite"`） |
| `empathy-line-1` / `empathy-line-2` | 两句微文案 |
| `waiting-state` | 2 秒后的中性等待态 |
| `stop-loss-view` | 止损页根节点 |
| `result-view` / `result-heading` | 结果页 |
| `fact-row-{id}` + `data-highlighted` | 事实行 |

### 可访问性

- 过渡态容器 `role="status"`、`aria-live="polite"`，不抢焦点。
- 两句文案切换使用 `opacity` 过渡；`prefers-reduced-motion: reduce` 时瞬时切换，但时间点不变。
- 按钮使用真实 `<button>`，键盘可操作；止损页焦点不移入隐藏区域。
- 颜色对比度：正文 `--ink` 对 `--bg` ≥ 7:1；次级文本 `--muted` 对 `--bg` ≥ 4.5:1。

## Risks / Trade-offs

- [固定 1.5 秒下限增加等待] → 请求与动画并行，且只在预检通过后启用；其余路径不等待。
- [慢模型下 2 秒后切换可能显得突兀] → 使用同一缓动与静态文案，不做闪跳；结果到达后再切视图。
- [情绪文案可能被视为「表演共情」] → 限定两句、无 emoji、无亲昵称呼；文案只承认情绪，不承诺陪伴。
- [敏感词断言误伤常驻声明] → 断言范围限定在 `hero-reception` 与过渡态容器。
- [CSS 大改影响对比度] → 令牌按对比度目标选取，并用 Playwright 读取计算值验证。
- [真实计时测试可能抖动] → 断言使用 50–100ms 容差，并记录点击时间戳而不是依赖固定 sleep。

## Migration Plan

1. 先改 CSS 令牌与排版，再改组件文案，最后改过渡态状态机；每步保持现有 e2e 通过。
2. 后端 `STOP_LOSS_MESSAGE` 与 `tests/test_session.py`、`tests/test_api.py` 的逐字断言同一次提交更新。
3. 旧止损文案与旧按钮标签的 e2e 断言同步替换；不保留双份文案。
4. 回滚：本变更为纯前端表现 + 一个后端常量，回滚对应提交即可；无数据迁移。
5. 归档顺序：先归档 `relationship-mirror-mvp`，再归档本变更，确保主 spec 的止损要求以本变更为最终版本。

## Open Questions

无。时间轴、止损即时切换、敏感词豁免范围均已在上述决策中确定。

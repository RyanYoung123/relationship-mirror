# Design

## Context

参见 `proposal.md`。现有产品已拥有两条独立输入字段、事实高亮与抽屉式锚点面板，但视觉语义仍不够完整：输入框主要依赖文字说明，事实行看起来像普通列表，锚点抽屉缺少统一进入节奏。`visual-stability` 已固定暖灰背景、标题衬线体、正文 1.8 行高与事实下划线，因此本设计只做补充，不重写设计系统。

同时需要避开两个现有约束：

- 不能引入机器人、人物或卡通 AI 人格；空态插画选择望远镜线稿。
- 主卡片无重阴影；锚点抽屉的轻微阴影只作为局部层级分离的例外。

## Goals / Non-Goals

**Goals:**

- 让用户在输入前理解「事实」与「想法」的差别，而不只依赖长说明。
- 让证据成为结果页的视觉主角，同时保持可读 ID 与文本映射。
- 用不遮挡内容的 SVG 细线明确证据引用关系。
- 把锚点面板做成克制的档案索引入口，而不是次要功能。
- 建立一致的等宽数字、字体回退、动效与底部安全留白。
- 保持减弱动效、键盘操作和文本可访问性。

**Non-Goals:**

- 不分析、关键词提取、重排、会话缓存、API schema 或公开 URL。
- 不引入新 UI 框架、远程字体、图片资源或组件库。
- 不将占位计数改为 300 字硬限制；现有 `maxLength=2000` 保留。
- 不用红色表达无据解读，不用夸张阴影、人物插画或大位移动画。
- 不用连线替代可读的证据 ID 或点击下划线高亮。

## Decisions

### 1. 设计令牌只增补、不改写现有语汇

保留 `--bg: #f7f6f3`、`--surface`、`--ink`、`--accent` 与既有小圆角。新增或统一：

```css
--font-display: "Noto Serif SC", "Songti SC", "STSong", Georgia, serif;
--font-body: "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif;
--font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
--ease-out: cubic-bezier(0.22, 1, 0.36, 1);
--motion-ui: 350ms;
```

- `E-###` 与字数使用 `--font-mono`；中文字形不可用时自然回退，不下载字体。
- 正文仍为 `16px / 1.8`，不改现有 `visual-stability` 基线。
- 主卡片继续使用无线或极浅边框，不添加重阴影。
- 抽屉、隐私弹窗的过渡统一为 `--motion-ui: 350ms`，`ease-out` / `ease-in-out`；事实高亮保留 `--motion-highlight: 240ms`。

### 2. 输入区：区分但不改变校验逻辑

新增 `field-control` 容器，保持原 label/textarea 结构，视觉差异由边框、轻微背景与标题小标记完成：

```text
[■] 发生了什么
  只写可观察到的行为、语言、时间和场景
  [ textarea ]
                      0/2000

[◇] 我当时怎么想的
  你的解读、情绪与推断
  [ textarea ]
                      0/2000
```

- 事实框沿用硬朗边框和小方点；想法框使用柔和背景与小菱形，不用表情或装饰性插画。
- 占位文本严格使用新文案，旧 `facts` / `thoughts` 状态、校验和提交 payload 不变。
- `CharCounter` 仅为展示组件，显示 `${value.length}/2000`，类名 `field-count`，`aria-live="off"` 避免每次按键打断屏幕阅读器。
- 计数在字段为空时隐藏，输入后从 `1/2000` 开始出现；`>=1500` 时以极淡辅助文字显示「请尽量简短」。`maxLength=2000` 继续由浏览器控制，不额外弹窗或阻止提交逻辑。
- 计数容器展 `pointer-events: none`、绝对定位于 textarea 容器右下，输入内边距预留避免文字遮挡。

### 3. 事实 Chip：证据优先但文本优先

`FactList` 的每一行改为可换行的证据标签，不破坏 `fact-row-E-*` testid 或 `data-highlighted`：

```tsx
<span className="fact-chip">
  <span className="fact-bracket" aria-hidden="true">[</span>
  <span className="fact-id">E-001</span>
  <span className="fact-separator" aria-hidden="true">:</span>
  <span className="fact-text">{fact.fact}</span>
  <span className="fact-bracket" aria-hidden="true">]</span>
</span>
```

- 背景使用极浅灰，ID 使用等宽体且色彩仍为 accent，非代码框或重标签按钮。
- 括号只是装饰，事实 ID 与正文仍真实存在于无障碍树。
- 行布局允许窄屏换行，不使用强制单行截断。
- 点击高亮继续在行下显示细线，Chip 不覆盖它。

### 4. SVG 证据连线：装饰性覆盖、真实关系由 ID 表达

新增 `EvidenceConnection.tsx`，放在 `.result-grid` 内并绝对定位：

```tsx
<svg className="evidence-connection" aria-hidden="true">
  <motion.path d={curve} pathLength={0.0} />
</svg>
```

坐标算法：

1. 读取当前选中的 `perspective-${selectedId}` 与每个 `fact-row-${evidenceId}` 的 `getBoundingClientRect()`。
2. 减去容器的 `getBoundingClientRect()`，转为本地 SVG 坐标。
3. 从推演卡片左缘中心起线，到事实 Chip 右缘中心结束。
4. 以三次贝塞尔绘制，连接线控制点只沿水平或垂直方向偏移，不移动卡片。
5. 使用 `viewBox="0 0 width height"`，SVG `pointer-events: none`、`position: absolute`、`aria-hidden="true"`。

响应与重绘：

- `useLayoutEffect` 在选中 ID 变化时计算，淡化前 measure，确保 DOM 已存在。
- 使用 `ResizeObserver` 和窗口 `resize` 重算，兼容窄屏单列与重新布局；找不到目标时清空 path。
- 使用 framer-motion 的 `pathLength` 在 350ms 内从 0 到 1，`prefers-reduced-motion` 时直接设 `pathLength: 1`。
- 一条解读引用多条证据时只渲染其真实引用数量。

连线之外仍需保留：`evidence_ids` 文字、事实 ID 和下划线，这保证用户不依赖动态连线即可理解映射。

### 5. 无据推演：虚线与图标降级，不改默认折叠

`PerspectiveCard` 根节点在 `unsupported: true` 时增加 `is-unsupported`：

```css
.perspective-card.is-unsupported {
  border-style: dashed;
  opacity: 0.62;
}

.perspective-card.is-unsupported .unsupported-hint-icon {
  color: var(--muted);
}
```

- 在 summary 文本前加入小号 `(?)` 标记，`aria-hidden="true"`，`title` 用于显示解释文案。
- 解释文本仍常驻，summary 仍可键盘展开；折叠逻辑、低置信度逻辑与边界声明完全保持。
- 不使用 red、`role="alert"` 或错误图标；opacity 只影响当前条目，不降低事实 Chip 对比。

### 6. 锚点面板：已有右侧结构上加转场和外链暗示

保留 `.anchor-index-layer` 与 `.anchor-index-panel` 右侧绝对定位，不重写 DOM 行为：

```css
.anchor-index-layer { backdrop-filter: blur(10px); }
.anchor-index-panel {
  animation: anchor-drawer-in 350ms ease-out;
  box-shadow: -8px 0 24px rgba(20, 24, 22, 0.1);
}
```

- 右侧抽屉 350ms 从 `translateX(24px)` + opacity 0 进入；小屏改为底部抽屉，从 `translateY(16px)` 进入，最大高度 80dvh。
- 仅用阴影区分抽屉与主背景，普通卡片不加阴影。
- 外链按钮尾部加 `span aria-hidden="true"` 的 `↗` 或轻量 SVG，不引入图标库；原按钮和 `window.open` 行为不变。
- Escape 关闭、背景点击关闭保持。关闭阶段使用 300ms，不改变挂载由 React 控制的简单逻辑。

### 7. 空态插画：望远镜而非人物

新增仅包含 SVG 路径的 `TelescopeIllustration`：

- 线条、望远镜支架和底座，宽度约 44px，`aria-hidden="true"`。
- 在 `no_match` 的 `.anchor-empty-state` 中展示，不渲染人物、表情或对话气泡。
- 空态主句保持原文，话题按钮、次级直搜和「关系不对？修改」保持优先级与交互。
- `anchor_status=error` 和 `needs_relationship` 不显示插画，也不创建额外出口。

### 8. 验证策略

- 输入：占位文案、视觉类名、0/2000、按键更新、1500 字符提示、2000 字符上限。
- Chip：字体族与背景、ID/正文/`data-highlighted` 可持续使用。
- 连线：选择 P-001 时两条 path，选择无据时不绘制连线；保留高亮和 ID 映射，不新增 dialog。
- 响应与减弱动效：resize 后不遮挡、坐标重新计算、减弱动效直接显示静态图。
- 无据：dashed border、opacity 与 `(?)` 提示、无红色。
- 锚点：抽屉 computed animation、backdrop blur、外链箭头、空态 SVG 与 `aria-hidden`。
- 全局：底部 padding ≥ 40px、无 `linear` / `bounce`、正文行高 ≥ 1.8。

## Risks / Trade-offs

- [连接线在小屏或字体测量时错位] → 使用父容器本地坐标、ResizeObserver 重算，找不到目标就不绘制；不依赖固定像素路径。
- [SVG 遮挡内容或成为新交互入口] → `pointer-events: none`、`aria-hidden`、极细半透明线条，ID/下划线仍是主语义。
- [opacity 0.6 降低无据项可读性] → 只作用于该单一卡片，默认文本尺寸不缩小；解释仍然可读，保留 native details。
- [字数提示可能被当作上限 300 字符] → 明确以现有 2000 为上限、1500 为轻提示点，不做 300 硬截断。
- [抽屉阴影突破现有无阴影约束] → spec 明确只限抽屉层级，主卡片和表单阴影仍为 `none`。
- [本地字体缺少中文等宽效果] → 使用系统回退，避免远程字体造成隐私/网络依赖。
- [连线对用户有潜在认知干扰] → 只在点击后出现、低透明度，并可在减弱动效下直接静态呈现。

## Migration Plan

1. 增补字体/动效令牌和输入区样式，不动表单数据契约。
2. 增加字段计数、事实 Chip 与无据样式。
3. 加入 SVG 连线及父容器/resize 计算，保持原高亮。
4. 为锚点抽屉添加动画、外链箭头和望远镜空态插画。
5. 增加对应 Playwright 并全量回归。

回滚只需移除视觉类名、字符计数、SVG 组件与插画；分析、API、缓存与 CLI 均不受数据迁移影响。

## Open Questions

无。输入字数阈值、望远镜插画、SVG 连线、动效时长和抽屉阴影边界均已确定。

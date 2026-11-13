# visual-stability Specification

## Purpose
用低饱和中性色、可读排版和克制的微交互，让界面传递稳定、可信、不评判的感受，而不是用装饰性视觉制造情绪刺激。

## Requirements

### Requirement: 中性背景与克制色彩

全站背景 SHALL 使用暖灰或低饱和中性色，基准值为 `#F7F6F3`。主表面 MUST NOT 使用大面积渐变；界面 MUST NOT 使用高饱和亮橙、亮粉作为主色，也 MUST NOT 出现机器人、笑脸或卡通角色等拟人化图形。

#### Scenario: 背景令牌生效

- **GIVEN** 任意页面完成渲染
- **WHEN** 读取 `body` 的背景色
- **THEN** 计算值 SHALL 为 `rgb(247, 246, 243)`
- **AND** 主容器的 `background-image` MUST NOT 包含 `linear-gradient` 或 `radial-gradient`

#### Scenario: 禁止拟人化装饰

- **GIVEN** 任意页面完成渲染
- **WHEN** 检查页面中的图像与装饰元素
- **THEN** MUST NOT 出现机器人、笑脸、卡通角色或 AI 人格形象
- **AND** MUST NOT 使用高饱和亮橙或亮粉作为大面积主色

### Requirement: 可读排版与留白

正文行高（line-height）SHALL 不小于字号的 1.8 倍；标题 SHALL 使用具有人文气息的衬线体，正文 SHALL 使用高易读无衬线体；页面主要区块之间 SHALL 保留不少于 24px 的垂直留白。

#### Scenario: 行距与字体族

- **GIVEN** 任意页面完成渲染
- **WHEN** 读取正文与主标题的计算样式
- **THEN** 正文的 `line-height` 与 `font-size` 之比 SHALL ≥ 1.8
- **AND** 主标题的 `font-family` SHALL 包含 `serif` 字体族

#### Scenario: 字号层级

- **GIVEN** 首页完成渲染
- **WHEN** 比较主标题、接纳文案与正文的字号
- **THEN** 主标题字号 SHALL 大于接纳文案字号
- **AND** 接纳文案字号 SHALL 小于主标题且不小于正文基准字号

### Requirement: 事实证据的克制高亮

用户点击某条替代视角时，对应事实证据 SHALL 通过极简下划线或水波纹扩散效果高亮，过渡时长 SHALL 在 200 至 300 毫秒之间。MUST NOT 使用弹窗、对话框或大幅位移动画来表达高亮。

#### Scenario: 下划线高亮而非弹窗

- **GIVEN** 结果页已渲染，事实行 `E-001`、`E-002` 被 `P-001` 引用
- **WHEN** 用户点击 `P-001`
- **THEN** `E-001` 与 `E-002` 的 `data-highlighted` SHALL 为 `"true"`
- **AND** 两个事实行 SHALL 显示可见的下划线或水波纹高亮
- **AND** 页面 MUST NOT 出现 `role="dialog"` 的高亮弹窗
- **AND** 高亮过渡时长 SHALL 在 0.2 至 0.3 秒之间

#### Scenario: 未被引用的证据保持安静

- **GIVEN** `P-001` 只引用 `E-001` 与 `E-002`
- **WHEN** 用户点击 `P-001`
- **THEN** `E-003` 的 `data-highlighted` SHALL 保持 `"false"`
- **AND** `E-003` MUST NOT 出现下划线或水波纹高亮

### Requirement: 克制的形状与圆角

界面 SHALL 使用小圆角、细边框与无重阴影的表面，呈现极简报告纸的质感。卡片、面板与输入控件的圆角 MUST NOT 超过 8px；按钮 MUST NOT 使用胶囊形圆角；主卡片 MUST NOT 使用装饰性阴影。

#### Scenario: 卡片、输入与按钮的圆角

- **GIVEN** 任意页面完成渲染
- **WHEN** 读取主要卡片、输入框与按钮的 `border-radius`
- **THEN** 卡片、面板与输入控件的圆角 SHALL ≤ 8px
- **AND** 按钮的圆角 SHALL ≤ 8px，且 MUST NOT 为高度的一半（不得呈胶囊形）
- **AND** 主卡片与面板的 `box-shadow` SHALL 为 `none`

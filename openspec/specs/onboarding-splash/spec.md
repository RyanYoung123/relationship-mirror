# onboarding-splash Specification

## Purpose
在不增加操作负担的前提下，用一次约 2 秒的纯文字开屏，让用户从现实进入「照见」的分析状态，并在同一会话内避免重复播放。

## Requirements

### Requirement: 首访开屏与时间轴

系统 SHALL 在用户首次进入网页时展示占满全屏的启动页，并按下述时间轴自动淡入与淡出；启动页 MUST NOT 包含按钮、复杂动画或跳转。

- 0.0–0.5 秒：居中淡入文字 Logo 与品牌名「照见 MIRROR」。
- 0.8–1.5 秒：在 Logo 下方淡入「人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。」
- 2.0 秒：整页遮罩开始淡出，露出背后的输入表单。

#### Scenario: 开屏动画展示

- **GIVEN** 用户首次打开「照见」网页
- **WHEN** 页面加载完成
- **THEN** 系统 SHALL 展示全屏 SplashScreen，且没有可点击按钮
- **AND** 第 0.0–0.5 秒 SHALL 淡入「照见 MIRROR」
- **AND** 第 0.8–1.5 秒 SHALL 淡入主理念文案
- **AND** 第 2.0 秒 SHALL 开始淡出遮罩
- **AND** 遮罩消失后 SHALL 自动露出输入表单，无需用户操作

#### Scenario: 同一会话内刷新不重复播放

- **GIVEN** 用户已经看过一次开屏
- **WHEN** 用户在同一会话内刷新页面
- **THEN** 系统 SHALL 使用 `sessionStorage` 记录已播放状态
- **AND** MUST NOT 再次播放 SplashScreen
- **AND** 输入表单 SHALL 立即可用

#### Scenario: 无操作与克制动效

- **GIVEN** SplashScreen 正在播放
- **WHEN** 用户点击页面任意位置
- **THEN** 系统 MUST NOT 因点击而跳转、打开新页面或跳过分析流程
- **AND** MUST NOT 出现旋转、弹跳、粒子或角色图形
- **AND** 在 `prefers-reduced-motion: reduce` 下 SHALL 取消淡入淡出，但保留 0.5 / 0.8 / 1.5 / 2.0 秒的时间点

#### Scenario: 不阻塞表单数据

- **GIVEN** SplashScreen 遮罩正在淡出
- **WHEN** 用户看到输入表单
- **THEN** 表单字段 SHALL 保持可编辑
- **AND** SplashScreen MUST NOT 持久化任何用户输入

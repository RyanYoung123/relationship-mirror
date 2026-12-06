# Spec Delta

## MODIFIED Requirements

### Requirement: 提交后的情绪确认过渡态

用户点击提交后，系统 SHALL 进入三句加载过渡态，并按以下时间轴展示指定文案：0.0–1.5 秒第一句，1.5–3.5 秒第二句（第二句 SHALL 停留 2.0 秒），3.5 秒直至后端返回第三句。第三句的省略号 SHALL 带有缓慢呼吸动画。遮罩总展示时长 MUST NOT 少于 4.5 秒；MUST NOT 使用旋转加载图标、「Loading」字样、半透明渐变或装饰性图标，背景 SHALL 为纯色 `#F7F6F3`。

#### Scenario: 快响应下的过渡序列

- **GIVEN** 用户点击「开始分析」，且分析接口在 2.0 秒返回
- **WHEN** 加载遮罩开始
- **THEN** 0.0–1.5 秒 SHALL 显示「我看到了你的委屈。」
- **AND** 1.5–3.5 秒 SHALL 显示「现在，让我们看看，除了你的推测，那些可观察的事实是什么。」
- **AND** 3.5–4.5 秒 SHALL 显示「正在整理事实与推演...」
- **AND** 遮罩 MUST NOT 在 4.5 秒前卸载
- **AND** 结果页 MUST NOT 在 4.5 秒前出现
- **AND** 全程 MUST NOT 出现 Spinner、卡通图标或「Loading」字样
- **AND** 遮罩背景 SHALL 为纯色 `#F7F6F3`，不得使用半透明或渐变遮罩

#### Scenario: 慢响应下的收束

- **GIVEN** 分析接口在 6.0 秒才返回
- **WHEN** 加载遮罩进行到 3.5 秒
- **THEN** 系统 SHALL 显示「正在整理事实与推演...」并保持省略号呼吸动画
- **AND** 遮罩 SHALL 在 6.0 秒接口返回后卸载
- **AND** 系统 MUST NOT 在 4.5 秒时提前进入结果页

#### Scenario: 减少动效下保留时间轴

- **GIVEN** 用户启用 `prefers-reduced-motion: reduce`
- **WHEN** 加载遮罩播放
- **THEN** 三句文案 SHALL 按相同时间点切换
- **AND** 淡入淡出与省略号呼吸动画 SHALL 被关闭或缩短
- **AND** 最短 4.5 秒总展示时长 SHALL 保持不变

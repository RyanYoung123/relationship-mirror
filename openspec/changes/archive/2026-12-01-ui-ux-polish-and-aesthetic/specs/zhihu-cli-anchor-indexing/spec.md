# Spec Delta

## MODIFIED Requirements

### Requirement: 纯索引锚点面板与唯一出口

前端锚点面板 SHALL 仅展示 CLI 提取的索引信息：`@答主昵称`、`《问题标题》`与前端生成的场景标签。面板 MUST NOT 展示任何回答正文、摘要或连续原文片段。面板 SHALL 从屏幕侧边滑出，背景高斯模糊并带极轻微阴影，形成档案索引质感。每张索引卡片唯一交互出口 SHALL 是「去知乎看看完整经历」，点击使用 `window.open(answer_url, '_blank')` 打开原帖；按钮右侧 SHALL 显示极小的外链箭头图标，MUST NOT 在当前页面嵌入知乎内容。

#### Scenario: 渲染纯索引锚点面板

- **GIVEN** 后端返回合法索引（`author_name`、`question_title`、`answer_url`）
- **WHEN** 前端渲染锚点面板
- **THEN** 面板 SHALL 显示 `@答主昵称`、`《问题标题》`及前端生成的场景标签
- **AND** 面板 MUST NOT 包含任何来自知乎的正文或摘要片段
- **AND** 每张卡片 SHALL 只有一个「去知乎看看完整经历」按钮

#### Scenario: 抽屉与外链入口

- **GIVEN** 用户点击「有人走过类似的路」
- **WHEN** 面板出现
- **THEN** 面板 SHALL 从右侧平滑滑入，时长 0.3–0.4 秒
- **AND** 背景 SHALL 使用高斯模糊，面板 SHALL 仅带极轻微阴影
- **AND** 「去知乎看看完整经历」右侧 SHALL 显示极小的外链箭头，且箭头仅作装饰
- **AND** 抽屉 SHALL 支持 Escape 关闭，不做大幅布局位移

#### Scenario: 点击跳转知乎原帖

- **GIVEN** 用户点击「去知乎看看完整经历」
- **WHEN** 触发点击事件
- **THEN** 浏览器 SHALL 通过 `window.open(answer_url, '_blank')` 打开原帖
- **AND** MUST NOT 在当前页面加载或嵌入知乎内容

## ADDED Requirements

### Requirement: 锚点空态的极简线稿

当锚点检索结果为空且状态为 `no_match` 时，入口区 SHALL 展示望远镜的极简线稿插画，搭配「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」插画 SHALL 为装饰元素，不替代文字、人物或 AI 人格，也不添加新的出口。

#### Scenario: 空态望远镜插画

- **GIVEN** `anchor_status=no_match`
- **WHEN** 用户渲染空态
- **THEN** 入口区 SHALL 展示望远镜线稿图标
- **AND** 空态 SHALL 使用固定主句「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」
- **AND** 望远镜图标 MUST 使用 `aria-hidden="true"`，文字语义不得依赖插画
- **AND** MUST NOT 使用机器人、人物、笑脸或卡通 AI 人格替代望远镜

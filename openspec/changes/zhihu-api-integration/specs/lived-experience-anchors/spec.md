# Spec Delta

## MODIFIED Requirements

### Requirement: 锚点面板仅有两个出口

锚点面板的出口 SHALL 只有「去原帖看看」与「向本人提问」。当答主开放咨询且 `consult_url` 非空时，「向本人提问」SHALL 作为高亮链接在新标签页打开；未开放咨询或 `consult_url` 为空时 SHALL 置灰不可点击。面板 MUST NOT 提供「和 TA 的 AI 分身聊天」或类似入口。

#### Scenario: 锚点面板不提供 AI 对话入口

- **GIVEN** 用户打开了锚点面板
- **WHEN** 用户浏览完原文片段
- **THEN** 面板底部 MUST NOT 存在「和 TA 的 AI 分身聊天」或类似按钮
- **AND** SHALL 仅存在「去原帖看看」和「向本人提问」

#### Scenario: 未开放咨询时按钮置灰

- **GIVEN** 命中的锚点答主未开放咨询
- **WHEN** 锚点面板渲染
- **THEN** 「向本人提问」SHALL 处于禁用状态
- **AND** 「去原帖看看」SHALL 保持可用

#### Scenario: 开放咨询时在新标签页打开

- **GIVEN** 锚点答主已开放咨询，且 `consult_url` 非空
- **WHEN** 用户点击「向本人提问」
- **THEN** 浏览器 SHALL 在新标签页打开 `consult_url`
- **AND** 该链接 SHALL 带有 `target="_blank"` 与 `rel="noopener noreferrer"`
- **AND** MUST NOT 打开任何 AI 对话或人格化界面

## ADDED Requirements

### Requirement: 离线同步锚点数据的加载与回退

系统 SHALL 支持读取 `data/anchor_library.json` 的扁平同步记录，并转换为锚点卡片：`content` → `excerpt`、`author_name` → `author`、`post_url` → `source_url`、`is_consult_open` → `consultation_open`，同时保留 `consult_url`。缺少 `license_status` 时 SHALL 默认 `pending`，缺少 `scene_tags` 时 SHALL 默认空数组。文件缺失或损坏时 SHALL 回退到内置 `src/mirror_api/data/anchors.json`；回退也不可用时 SHALL 使用空锚点库，页面 MUST NOT 崩溃。

#### Scenario: 成功加载扁平同步数据

- **GIVEN** `data/anchor_library.json` 包含 3 条合法扁平记录
- **WHEN** 应用启动并加载锚点仓库
- **THEN** 系统 SHALL 生成 3 个锚点卡片，字段按上述映射转换
- **AND** 未提供 `license_status` 的记录 SHALL 为 `pending`，不会出现在用户界面
- **AND** 人工标记为 `licensed` 且场景标签匹配的记录 SHALL 正常参与锚点匹配

#### Scenario: 同步文件损坏时回退

- **GIVEN** `data/anchor_library.json` 不是合法 JSON 或字段校验失败
- **WHEN** 应用启动
- **THEN** 系统 SHALL 回退到内置 `src/mirror_api/data/anchors.json`
- **AND** 页面 SHALL 正常渲染，MUST NOT 因锚点加载失败而崩溃

#### Scenario: 同步文件缺失时回退

- **GIVEN** `data/anchor_library.json` 不存在
- **WHEN** 应用启动
- **THEN** 系统 SHALL 使用内置锚点文件
- **AND** 用户界面 SHALL 保持可用

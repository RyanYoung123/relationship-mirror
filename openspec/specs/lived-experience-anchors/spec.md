# lived-experience-anchors Specification

## Purpose
当某条替代视角命中预置场景标签时，提供一个通向真实他人经历的入口：只展示已授权答主的原文与出处，不生成任何人设，也不在面板中提供 AI 对话。

## Requirements

### Requirement: 静态锚点库

系统 SHALL 内置 3 至 5 条静态答主经历锚点，MVP 阶段 MUST NOT 调用实时外部 API 检索或生成锚点。每条锚点 SHALL 包含原文片段、作者名、原帖链接、发布时间、赞同数、授权状态、场景标签与是否开放咨询。

#### Scenario: 锚点数据完整

- **GIVEN** 锚点库加载完成
- **WHEN** 检查任一锚点条目
- **THEN** 该条目 SHALL 包含原文片段、作者名、原帖链接、发布时间、赞同数、授权状态、场景标签与咨询开放标记
- **AND** 条目总数 SHALL 在 3 到 5 之间

### Requirement: 未授权锚点不可见

标记为 unlicensed 的锚点 MUST NOT 出现在任何用户的界面中，匹配逻辑 SHALL 在返回结果前过滤掉未授权条目。

#### Scenario: 未授权锚点不出现

- **GIVEN** 某条锚点数据标记为 unlicensed
- **WHEN** 匹配逻辑运行
- **THEN** 该锚点 MUST NOT 出现在任何用户的界面中
- **AND** API 响应中 MUST NOT 包含该条目的原文或作者信息

### Requirement: 场景标签触发入口

当解读层某个替代视角的场景标签命中锚点库中已授权锚点的场景标签时，该视角旁 SHALL 显示入口「有人走过类似的路」。

#### Scenario: 锚点触发与展示

- **GIVEN** 解读层中有一条场景标签为「冷暴力」的替代视角
- **WHEN** 锚点库中存在一条场景标签为「冷暴力」的已授权答主经历
- **THEN** 该视角旁 SHALL 显示「有人走过类似的路」
- **AND** 点击后展示原文引用，并标注「这是 @某某 在 2023 年记录的真实经历，不是 AI 的推演」

### Requirement: 锚点面板只展示真实内容

锚点面板 SHALL 展示答主原文片段、作者名、原帖链接、发布时间、赞同数与授权状态标识。MUST NOT 展示任何由 AI 生成的「答主说……」内容或模拟答主口吻的文本。

#### Scenario: 面板不含 AI 生成内容

- **GIVEN** 用户打开某个锚点面板
- **WHEN** 面板渲染
- **THEN** 面板内所有文本 SHALL 来自锚点原文或结构化元数据
- **AND** MUST NOT 出现由 AI 生成的答主观点或模拟口吻内容

### Requirement: 锚点面板仅有两个出口

锚点面板的出口 SHALL 只有「去原帖看看」与咨询按钮。前端 SHALL 优先读取 `is_consult_open`，缺失时回退 `consultation_open`。未开放咨询或 `consult_url` 为空时，咨询按钮 SHALL 显示为置灰不可点击的「暂未开放咨询」，并在下方显示「你可以去原帖评论区参与讨论，或直接在知乎发起提问。」；开放咨询且 `consult_url` 非空时，按钮 SHALL 显示「向 @<author> 提问」，点击 SHALL 通过 `window.open(consult_url, '_blank')` 打开。「去原帖看看」SHALL 始终存在，并通过 `window.open(source_url, '_blank')` 打开。面板 MUST NOT 提供「和 TA 的 AI 分身聊天」或类似入口。

#### Scenario: 锚点面板不提供 AI 对话入口

- **GIVEN** 用户打开了锚点面板
- **WHEN** 用户浏览完原文片段
- **THEN** 面板底部 MUST NOT 存在「和 TA 的 AI 分身聊天」或类似按钮
- **AND** SHALL 仅存在「去原帖看看」与咨询按钮

#### Scenario: 未开放咨询时按钮置灰

- **GIVEN** 命中的锚点答主未开放咨询，或 `consult_url` 为空
- **WHEN** 锚点面板渲染
- **THEN** 咨询按钮 SHALL 显示「暂未开放咨询」并处于禁用状态
- **AND** 按钮下方 SHALL 显示「你可以去原帖评论区参与讨论，或直接在知乎发起提问。」
- **AND** 「去原帖看看」SHALL 保持可用

#### Scenario: 开放咨询时在新标签页打开

- **GIVEN** 锚点答主已开放咨询，且 `consult_url` 非空
- **WHEN** 用户点击「向 @<author> 提问」
- **THEN** 浏览器 SHALL 通过 `window.open(consult_url, '_blank')` 打开咨询链接
- **AND** 点击「去原帖看看」SHALL 通过 `window.open(source_url, '_blank')` 打开原帖
- **AND** MUST NOT 打开任何 AI 对话或人格化界面

### Requirement: 离线同步锚点数据的加载与回退

系统 SHALL 支持读取 `data/anchor_library.json` 的扁平同步记录，并转换为锚点卡片：`content` → `excerpt`、`author_name` → `author`、`post_url` → `source_url`、`is_consult_open` → `consultation_open`，同时保留 `is_consult_open` 与 `consult_url`。缺少 `license_status` 时 SHALL 默认 `pending`，缺少 `scene_tags` 时 SHALL 默认空数组。文件缺失或损坏时 SHALL 回退到内置 `src/mirror_api/data/anchors.json`；回退也不可用时 SHALL 使用空锚点库，页面 MUST NOT 崩溃。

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

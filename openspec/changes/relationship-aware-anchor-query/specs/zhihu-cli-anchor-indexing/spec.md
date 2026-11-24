# Spec Delta

## MODIFIED Requirements

### Requirement: 具体场景关键词提取

系统 SHALL 从同一条事实文本中识别主体与具体行为，生成 1–3 个检索词。请求提供 `relationship_subject` 时，系统 SHALL 使用该主体替代事实中的代词；否则从事实中识别主体。能识别主体时输出 `<主体> <行为>`，否则输出 `<行为>`。结果 MUST NOT 包含 `边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词；没有具体行为时 SHALL 返回空列表。

#### Scenario: 同事抢功

- **GIVEN** 事实包含「同事抢了我的项目功劳」，且场景标签包含「边界不清」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「同事 抢功」
- **AND** `anchor_keywords` MUST NOT 包含「边界」或「职场冲突」

#### Scenario: 父母贬低

- **GIVEN** 事实包含「父母总是否定我、贬低我」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「父母 贬低」
- **AND** `anchor_keywords` MUST NOT 包含「家庭沟通」或「边界」

#### Scenario: 男朋友不回消息

- **GIVEN** 事实包含「男朋友不回消息」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「男朋友 不回消息」
- **AND** 结果 MUST NOT 包含任何抽象词

#### Scenario: 对象因为太忙而没回消息

- **GIVEN** 事实包含「对象因为太忙而没回消息」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「对象 不回消息」
- **AND** 主体 MUST NOT 因为口语行为词未命中而丢失

#### Scenario: 伴侣敷衍

- **GIVEN** 事实包含「伴侣最近很敷衍」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「伴侣 敷衍」

#### Scenario: 事实只有代词时注入关系主体

- **GIVEN** 事实包含「他一直没有回复」，请求提供 `relationship_subject=男朋友`
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「男朋友 不回消息」
- **AND** 系统 MUST NOT 只输出「不回消息」

#### Scenario: 其他关系作为主体

- **GIVEN** 请求提供 `relationship_subject=婆婆`
- **WHEN** 系统提取关键词
- **THEN** 关键词主体 SHALL 使用「婆婆」
- **AND** 不得替换成「家人」或「对方」

#### Scenario: 只有抽象词时不检索

- **GIVEN** 事实只包含「我们之间没有边界」
- **WHEN** 系统提取关键词
- **THEN** 结果 SHALL 为空
- **AND** `used_keyword` SHALL 为 `null`
- **AND** 系统 MUST NOT 调用 CLI

#### Scenario: 去重且最多三个

- **GIVEN** 多条事实同时命中多个具体行为
- **WHEN** 系统提取关键词
- **THEN** 结果 SHALL 去重并保持首次出现顺序
- **AND** 结果数量 MUST NOT 超过 3 个

### Requirement: 前端标签与空态直搜

前端 SHALL 根据后端 `anchor_keywords` 自行生成场景标签，MUST NOT 直接使用 CLI 返回的原始 `Title` 或 `ContentText`。当 `anchor_indexes` 为空时，前端 SHALL 根据 `anchor_status` 渲染：`needs_relationship` 只显示「补充关系后再匹配」，不提供直搜入口；`no_match` 使用 `used_keyword` 显示直搜文案，若 `used_keyword` 为 `null` 则只显示主句。

#### Scenario: 基于关键词生成标签

- **GIVEN** 后端关键词为「冷暴力」和「不回消息」
- **WHEN** 前端渲染索引面板
- **THEN** 前端 SHALL 展示系统生成的标签（如「冷暴力 · 沟通中断」「回应缺失」）
- **AND** MUST NOT 直接将 CLI 原始 `Title` 或 `ContentText` 当作标签

#### Scenario: 空列表的直搜兜底

- **GIVEN** `anchor_indexes` 为空且 `used_keyword` 为「男朋友 不回消息」，`anchor_status=no_match`
- **WHEN** 结果页渲染
- **THEN** 页面 SHALL 展示「暂时没有找到完全匹配的经历。[去知乎直接搜索‘男朋友 不回消息’]」
- **AND** 点击该入口 SHALL 在新标签页打开知乎搜索页

#### Scenario: used_keyword 优先于 anchor_keywords

- **GIVEN** `anchor_keywords` 为 `["冷暴力"]`，`used_keyword` 为「同事 抢功」，`anchor_indexes` 为空
- **WHEN** 结果页渲染
- **THEN** 兜底文案 SHALL 使用「同事 抢功」
- **AND** MUST NOT 使用 `anchor_keywords[0]` 替换显示

#### Scenario: used_keyword 为空时的空态

- **GIVEN** `anchor_indexes` 为空且 `used_keyword` 为 `null`，`anchor_status=no_match`
- **WHEN** 结果页渲染
- **THEN** 页面 SHALL 只显示「暂时没有找到完全匹配的经历。」
- **AND** MUST NOT 拼接任何关键词
- **AND** MUST NOT 提供通用知乎搜索入口

#### Scenario: 关系缺失时不提供直搜

- **GIVEN** `anchor_status=needs_relationship` 且 `used_keyword=null`
- **WHEN** 结果页渲染
- **THEN** 页面 SHALL 显示「补充关系后再匹配」
- **AND** MUST NOT 显示任何知乎直搜按钮
- **AND** 用户 SHALL 能在当前结果页补充关系并触发重匹配

## ADDED Requirements

### Requirement: 锚点状态与关系缺失

`OkResponse` SHALL 包含 `anchor_status`，取值为 `matched`、`no_match`、`needs_relationship`。当 `relationship_type=unknown` 时，系统 SHALL 设置 `anchor_status=needs_relationship`、`used_keyword=null`、`anchor_keywords=[]`、`anchor_indexes=[]`，且 MUST NOT 调用 CLI。关系已知时 SHALL 使用 `matched` 或 `no_match`。

#### Scenario: 未知关系返回 needs_relationship

- **GIVEN** 用户选择「不确定」
- **WHEN** 分析响应生成
- **THEN** `anchor_status` SHALL 为 `needs_relationship`
- **AND** `used_keyword` SHALL 为 `null`
- **AND** `anchor_keywords` SHALL 为空
- **AND** `anchor_indexes` SHALL 为空
- **AND** CLI MUST NOT 被调用

#### Scenario: 已知关系无匹配

- **GIVEN** 关系已知且 CLI/重排没有保留候选
- **WHEN** 分析响应生成
- **THEN** `anchor_status` SHALL 为 `no_match`
- **AND** `used_keyword` SHALL 保留实际查询词

### Requirement: 锚点重匹配

系统 SHALL 提供 `POST /api/anchors/rematch`，接受 `analysis_id`、当前 `facts`、当前 `perspectives` 与关系上下文。重匹配 SHALL 只执行关键词提取、CLI 与语义重排，MUST NOT 重跑三次分析 LLM。每个 `analysis_id` 最多允许 2 次有效重匹配；`unknown` 不计次且 MUST NOT 调用 CLI。

#### Scenario: 补充关系后重匹配

- **GIVEN** 当前结果页为 `needs_relationship`，用户补充「男朋友」
- **WHEN** 调用重匹配接口
- **THEN** 系统 SHALL 使用「男朋友 不回消息」查询
- **AND** SHALL 只执行关键词提取、CLI 与重排
- **AND** MUST NOT 重新调用事实、解读或行动阶段

#### Scenario: 其他关系重匹配

- **GIVEN** 用户选择「其他」，输入「婆婆」并选择家庭大类
- **WHEN** 调用重匹配接口
- **THEN** 查询主体 SHALL 为「婆婆」
- **AND** 重排关系类型 SHALL 为 `family`

#### Scenario: 未知关系不调用 CLI

- **GIVEN** 重匹配请求的 `relationship_type=unknown`
- **WHEN** 系统处理请求
- **THEN** MUST NOT 调用 CLI
- **AND** 返回 `anchor_status=needs_relationship`

#### Scenario: 超过重匹配次数

- **GIVEN** 同一 `analysis_id` 已完成 2 次有效重匹配
- **WHEN** 发起第 3 次
- **THEN** 系统 SHALL 拒绝请求
- **AND** MUST NOT 调用 CLI

### Requirement: 显式关系上下文优先

当请求提供 `relationship_type` 时，语义重排 SHALL 将其作为用户关系类型，而不是从事实中的代词推断。候选的关系类型仍由重排判断；只有与显式关系类型一致且冲突性质匹配的候选才可保留。`relationship_type=unknown` 时 MUST NOT 返回候选。

#### Scenario: 显式伴侣关系优先

- **GIVEN** 请求显式设置 `relationship_type=romantic`
- **AND** 事实只写「他一直没有回复」
- **WHEN** 执行语义重排
- **THEN** 用户关系类型 SHALL 为 `romantic`
- **AND** 不得因为事实只有「他」而判为 `unknown`

#### Scenario: 未知显式关系不返回候选

- **GIVEN** 请求设置 `relationship_type=unknown`
- **WHEN** 执行锚点检索
- **THEN** MUST NOT 调用重排 LLM
- **AND** `anchor_indexes` SHALL 为空

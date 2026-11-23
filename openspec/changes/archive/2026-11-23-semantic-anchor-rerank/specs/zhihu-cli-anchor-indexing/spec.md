# Spec Delta

## MODIFIED Requirements

### Requirement: 具体场景关键词提取

系统 SHALL 从同一条事实文本中识别主体与具体行为，生成 1–3 个检索词。能识别主体时输出 `<主体> <行为>`，否则输出 `<行为>`；主体 SHALL 保留用户原词，如 `男朋友`、`对象`、`同事`、`父母`。行为词 SHALL 覆盖口语表达，包括 `没回消息`、`没回复`、`未回复`、`没理我`、`微信不回`、`电话不接`、`敷衍`、`不主动`、`回避`。结果 MUST NOT 包含 `边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词；没有具体行为时 SHALL 返回空列表。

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

### Requirement: CLI 输出清洗与索引最小化

系统 SHALL 从 CLI 的 `Data.Items` 中只保留 `ContentType == "Answer"` 的条目，并只输出 `author_name`、`question_title`、`answer_url` 三个字段，最多 5 条。候选的 `Title` 与 `ContentText` MAY 在内存中短暂保留，仅供语义重排使用；MUST NOT 返回前端、写入日志、写入错误信息或持久化。系统 MUST DISCARD Article、HTML 正文与任何其他长文本。

#### Scenario: 丢弃长文本

- **GIVEN** CLI 输出包含 `AuthorName`、`Title`、`Url`、`ContentText` 与 `Content`
- **WHEN** 后端解析并完成语义重排
- **THEN** `anchor_indexes` 只包含三个索引字段
- **AND** API 响应、日志与存储中 MUST NOT 出现 `ContentText` 或 `Content`

#### Scenario: 识别真实 CLI 的作者字段

- **GIVEN** `Data.Items` 中的条目包含 `AuthorName`、`Title`、`Url` 与 `ContentType: "Answer"`
- **WHEN** 系统构建索引
- **THEN** `author_name` SHALL 取 `AuthorName`
- **AND** 条目 MUST NOT 因为缺少 `Author.Name` 而被丢弃

#### Scenario: 只保留回答

- **GIVEN** `Data.Items` 同时包含 `ContentType: "Answer"` 与 `ContentType: "Article"`
- **WHEN** 系统构建索引
- **THEN** `anchor_indexes` SHALL 只包含 Answer 条目
- **AND** Article 条目 MUST 被跳过

#### Scenario: 跳过无效条目

- **GIVEN** CLI 返回超过 5 条结果，其中部分缺少作者、标题或链接
- **WHEN** 系统构建索引
- **THEN** 有效条目 SHALL 最多 5 条
- **AND** 缺少必要字段的条目 MUST 被跳过

## ADDED Requirements

### Requirement: Semantic Reranking for Anchor Match

系统 SHALL 在把 CLI 候选索引交给前端之前，对最多 5 条 Answer 候选执行一次语义重排。重排 SHALL 同时判断关系类型（伴侣 / 家庭 / 职场 / 朋友 / 陌生人 / 未知）与冲突性质（忙碌忽视 / 误会 / 厌烦 / 控制 / 背叛 / 猜疑 / 边界 / 回避 / 其他）。只有关系类型和冲突性质都与用户上下文匹配的候选才可保留；仅事件表面相同、但关系类型或冲突性质不同的候选 MUST 被丢弃。关系或冲突无法确定时 MUST 丢弃。全部候选被丢弃时 SHALL 返回空 `anchor_indexes`。

#### Scenario: 表面匹配被丢弃

- **GIVEN** 用户是伴侣关系，冲突性质是「忙碌忽视」
- **AND** 候选是「相亲对象觉得我烦所以不回消息」，关系类型为陌生人、冲突性质为厌烦
- **WHEN** 执行语义重排
- **THEN** 该候选 MUST 被丢弃
- **AND** `anchor_indexes` MUST NOT 包含该候选

#### Scenario: 内核匹配被保留

- **GIVEN** 用户是伴侣关系，冲突性质是「忙碌忽视」
- **AND** 候选也是伴侣关系、冲突性质为忙碌忽视
- **WHEN** 执行语义重排
- **THEN** 该候选 SHALL 被保留

#### Scenario: 职场内核匹配

- **GIVEN** 用户是职场关系，冲突性质是「功劳被抢」
- **AND** 候选也是职场关系、冲突性质为功劳被抢
- **WHEN** 执行语义重排
- **THEN** 该候选 SHALL 被保留

#### Scenario: 关系类型不同

- **GIVEN** 用户是伴侣关系，候选是父母控制
- **WHEN** 执行语义重排
- **THEN** 候选 MUST 被丢弃
- **AND** 不得因为都涉及「控制」或「不回消息」而保留

#### Scenario: 全部候选被丢弃

- **GIVEN** CLI 返回的候选全部与用户的关系类型或冲突性质不匹配
- **WHEN** 语义重排完成
- **THEN** `anchor_indexes` SHALL 为空
- **AND** `used_keyword` SHALL 保持不变
- **AND** 前端 SHALL 使用既有空态兜底

#### Scenario: 重排超时或报错

- **GIVEN** 语义重排超过配置超时，或 LLM 返回错误
- **WHEN** 返回分析响应
- **THEN** `anchor_indexes` SHALL 为空
- **AND** 分析响应仍 SHALL 为 200
- **AND** 系统 MUST NOT 回退为展示未重排的候选

### Requirement: Rerank Privacy Boundary

候选的 `Title` 与 `ContentText` MAY 仅为了当前语义重排发送给配置的 LLM 供应商。它们 MUST NOT 出现在 API 响应、日志、错误信息或持久化存储中。重排 MUST NOT 发送用户原始 `thoughts`；用户侧输入 SHALL 只使用已清洗的事实与派生的关系/冲突信息。

#### Scenario: 摘要不进入 API 或日志

- **GIVEN** 候选包含 `ContentText`
- **WHEN** 语义重排完成并生成分析响应
- **THEN** API 响应、日志与错误信息中 MUST NOT 出现该 `ContentText`
- **AND** 内存中的候选摘要在重排完成后 SHALL 被丢弃

#### Scenario: 不发送原始想法

- **GIVEN** 用户填写了原始 `thoughts`
- **WHEN** 构造重排请求
- **THEN** 请求 MUST NOT 包含 `thoughts` 原文
- **AND** 只 SHALL 使用已清洗事实与派生标签

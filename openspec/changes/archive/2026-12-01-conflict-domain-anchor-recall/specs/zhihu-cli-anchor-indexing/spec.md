# Spec Delta

## MODIFIED Requirements

### Requirement: 具体场景关键词提取

系统 SHALL 从同一条事实文本中识别主体与具体行为，生成 1–3 个检索词。请求提供 `relationship_subject` 时，系统 SHALL 使用该主体替代事实中的代词；否则从事实中识别主体。能识别主体时输出 `<主体> <行为>`，否则输出 `<行为>`。系统 SHALL 优先使用现有确定性规则；提取不到有效查询词时，才允许调用一次结构化冲突域解析器，并按冲突域与规范化关系主体应用确定性查询模板。债务/金钱冲突输出「借钱不还」，职场功劳冲突输出「抢功」。查询主体 SHALL 使用规范化查询主体：`好朋友`→`朋友`、`老员工`→`同事`，其他显式主体保留原词。结果 MUST NOT 包含 `边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词；没有具体行为时 SHALL 返回空列表。

#### Scenario: 同事抢功

- **GIVEN** 事实包含「同事抢了我的项目功劳」，且场景标签包含「边界不清」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「同事 抢功」
- **AND** `anchor_keywords` MUST NOT 包含「边界」或「职场冲突」

#### Scenario: 朋友借钱不还

- **GIVEN** 事实同时包含「借给好朋友 5000 块钱」「问能不能把钱还我」「他说最近手头紧」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「朋友 借钱不还」
- **AND** `anchor_keywords` MUST NOT 包含「钱」「朋友」等宽泛单词

#### Scenario: 职场功劳被冒领

- **GIVEN** 事实同时包含「同组的老员工抢在我前面发言」「方案框架是他搭的」「细节让新人补充」
- **WHEN** 系统提取关键词
- **THEN** `used_keyword` SHALL 为「同事 抢功」
- **AND** 查询主体 MUST NOT 是「领导」

#### Scenario: 低置信度冲突域映射查询模板

- **GIVEN** 确定性关键词为空，resolver 返回 `conflict_domain=debt` 且证据、置信度合法
- **WHEN** 系统构造 CLI 查询
- **THEN** 系统 SHALL 使用「朋友 借钱不还」
- **AND** `used_keyword` MUST 与实际传给 CLI 的 `--query` 一致

#### Scenario: 结构化冲突域不得生成自由查询词

- **GIVEN** resolver 返回的 `conflict_domain=other` 或证据/置信度不合法
- **WHEN** 系统处理解析结果
- **THEN** 系统 MUST NOT 使用模型自由生成的搜索词、URL 或未经模板批准的标签
- **AND** 查询词 SHALL 为空，状态按既有 `no_match` 处理

#### Scenario: 查询主体归一化

- **GIVEN** 关系主体为「好朋友」或「老员工」
- **WHEN** 系统构造 CLI 查询词
- **THEN** 查询主体 SHALL 分别归一化为「朋友」与「同事」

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

### Requirement: 关键词召回验收

系统 SHALL 提供默认跳过的真实 CLI 召回验收，覆盖「男朋友 不回消息」「同事 抢功」「父母 贬低」「朋友 借钱不还」四个场景。只有显式设置 `ZHIHU_CLI_LIVE=1` 时才调用真实 CLI；开启后每个场景 SHALL 至少返回 1 条 `ContentType == "Answer"` 的合法索引，并记录场景、冲突域、返回数量与最终状态。该验收会消耗 CLI 配额，MUST NOT 进入默认 CI。

#### Scenario: 默认跳过真实调用

- **GIVEN** 未设置 `ZHIHU_CLI_LIVE`
- **WHEN** 运行默认测试套件
- **THEN** live 测试 SHALL 被跳过
- **AND** MUST NOT 执行任何真实 CLI 搜索

#### Scenario: 三个场景均至少召回一条回答

- **GIVEN** 设置 `ZHIHU_CLI_LIVE=1` 且 CLI 可用
- **WHEN** 依次搜索「男朋友 不回消息」「同事 抢功」「父母 贬低」
- **THEN** 每个场景 SHALL 至少返回 1 条 `ContentType == "Answer"` 的索引
- **AND** 每条索引 SHALL 只包含 `author_name`、`question_title`、`answer_url`
- **AND** 返回空结果的场景 SHALL 使测试失败并指出该场景

#### Scenario: 债务场景同样召回至少一条回答

- **GIVEN** 设置 `ZHIHU_CLI_LIVE=1` 且 CLI 可用
- **WHEN** 搜索「朋友 借钱不还」
- **THEN** 该场景 SHALL 至少返回 1 条 `ContentType == "Answer"` 的索引
- **AND** 返回空结果时测试 SHALL 失败并指出该场景
- **AND** 默认 CI MUST NOT 执行该真实调用

#### Scenario: 真实召回记录可定位

- **GIVEN** live 测试已完成
- **WHEN** 读取召回记录
- **THEN** 每个场景 SHALL 记录 `conflict_domain`、实际查询、候选数量与最终状态
- **AND** 记录 MUST NOT 包含原始 `thoughts`、候选正文或证据全文

### Requirement: Semantic Reranking for Anchor Match

系统 SHALL 在把 CLI 候选索引交给前端之前，对最多 5 条 Answer 候选执行一次语义重排。重排 SHALL 同时判断关系类型（伴侣 / 家庭 / 职场 / 朋友 / 陌生人 / 未知）与冲突性质（忙碌忽视 / 误会 / 厌烦 / 控制 / 背叛 / 猜疑 / 边界 / 回避 / 其他）。只有关系类型和冲突性质都与用户上下文匹配的候选才可保留；仅事件表面相同、但关系类型或冲突性质不同的候选 MUST 被丢弃。显式提供冲突域时，重排 SHALL 优先使用该值；未提供时保留模型判断。冲突域枚举仅增量增加 `debt` 与 `work_credit`。关系或冲突无法确定时 MUST 丢弃。全部候选被丢弃时 SHALL 返回空 `anchor_indexes`。

#### Scenario: 表面匹配被丢弃

- **GIVEN** 用户是伴侣关系，冲突性质是「忙碌忽视」
- **AND** 候选是「相亲对象觉得我烦所以不回消息」，关系类型为陌生人、冲突性质为厌烦
- **WHEN** 执行语义重排
- **THEN** 该候选 MUST 被丢弃
- **AND** `anchor_indexes` MUST NOT 包含该候选

#### Scenario: 显式冲突域优先于模型判断

- **GIVEN** 请求显式提供 `conflict=work_credit`
- **AND** 候选的关系与功劳冲突均符合该冲突域
- **WHEN** 执行语义重排
- **THEN** 重排 SHALL 使用 `work_credit` 作为用户冲突域
- **AND** 该候选 SHALL 被保留

#### Scenario: 债务冲突按领域匹配

- **GIVEN** 请求显式提供 `conflict=debt`
- **AND** 候选是借钱不还相关回答
- **WHEN** 执行语义重排
- **THEN** 该候选 SHALL 被保留
- **AND** 与该冲突域无关的回答 MUST 被丢弃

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

### Requirement: 锚点话题推荐

`OkResponse` 与 `AnchorRematchResponse` SHALL 包含可选的 `anchor_topic`，取值为 `romantic`、`family`、`work`、`friend`、`stranger`、`general`，并增量允许 `friend_debt` 与 `work_credit`。前端空态 SHALL 根据 `anchor_topic` 展示对应话题标签与知乎搜索 URL，MUST NOT 固定使用「亲密关系与沟通」。`needs_relationship`、`unknown` 或 `error` 时 `anchor_topic` SHALL 为 `null`，空态不展示话题入口；旧缓存缺少该字段时 SHALL 回退为 `general`。

#### Scenario: 债务冲突推荐金钱话题

- **GIVEN** `conflict_domain=debt` 且 `anchor_status=no_match`
- **WHEN** 结果页渲染空态
- **THEN** 话题按钮 SHALL 显示「去「朋友关系与金钱」看看」
- **AND** 点击 SHALL 打开对应的知乎搜索 URL

#### Scenario: 职场功劳冲突推荐职场功劳话题

- **GIVEN** `conflict_domain=work_credit` 且 `anchor_status=no_match`
- **WHEN** 结果页渲染空态
- **THEN** 话题按钮 SHALL 显示「去「职场功劳与沟通」看看」
- **AND** 点击 SHALL 打开对应的知乎搜索 URL
- **AND** MUST NOT 使用亲密关系或通用关系话题代替

#### Scenario: 工作关系推荐职场话题

- **GIVEN** 关系类型为 `work`，`anchor_status=no_match` 且 `anchor_topic=work`
- **WHEN** 结果页渲染空态
- **THEN** 话题按钮 SHALL 显示「去「职场沟通与边界」看看」
- **AND** 点击 SHALL 打开对应的知乎搜索 URL
- **AND** MUST NOT 显示「亲密关系与沟通」

#### Scenario: 朋友关系推荐朋友话题

- **GIVEN** 关系类型为 `friend`，`anchor_status=no_match` 且 `anchor_topic=friend`
- **WHEN** 结果页渲染空态
- **THEN** 话题按钮 SHALL 显示「去「朋友关系与沟通」看看」
- **AND** 点击 SHALL 打开对应的知乎搜索 URL

#### Scenario: 旧缓存回退通用话题

- **GIVEN** 结果来自旧缓存，缺少 `anchor_topic`
- **WHEN** 结果页渲染空态
- **THEN** 前端 SHALL 使用 `general` 话题「人际关系与沟通」
- **AND** MUST NOT 使用「亲密关系与沟通」作为默认值

## ADDED Requirements

### Requirement: 结构化冲突域解析

当确定性关键词为空时，系统 MAY 调用一次 `ConflictDomainResolver`。resolver SHALL 只读取已清洗 facts 与 perspectives，不发送原始 `thoughts`，并仅输出预置 `conflict_domain`、`evidence`、`confidence`。证据 MUST 能在 facts 或 perspectives 文本中找到。`other` 不得生成查询词；证据不存在、置信度低于阈值、超时或非法输出 MUST 回退 `no_match`，不得阻塞分析。

#### Scenario: 合法结构化冲突域被采用

- **GIVEN** 确定性关键词为空，resolver 返回 `conflict_domain=work_credit`、可定位证据与 `confidence=0.85`
- **WHEN** 系统校验解析结果
- **THEN** 系统 SHALL 接受该冲突域并用于查询模板和重排
- **AND** MUST NOT 将自由文本当作搜索词

#### Scenario: 证据不存在时拒绝采用

- **GIVEN** resolver 返回的 `evidence` 不存在于 facts 或 perspectives 中
- **WHEN** 系统校验解析结果
- **THEN** 系统 MUST NOT 采用该冲突域
- **AND** 不得调用 CLI，最终状态 SHALL 为 `no_match`

#### Scenario: 超时或低置信度回退

- **GIVEN** resolver 超时、返回非法 JSON 或置信度低于阈值
- **WHEN** 系统处理失败
- **THEN** 系统 SHALL 回退 `no_match`
- **AND** 事实、视角、行动和主响应状态保持 200
- **AND** 日志 MUST NOT 包含原始事实、想法、证据或关键词

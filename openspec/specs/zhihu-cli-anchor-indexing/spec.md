# zhihu-cli-anchor-indexing Specification

## Purpose
在分析完成后通过官方 Zhihu CLI 获取真实经历索引，只把答主、问题标题与回答链接交给前端，不保存或展示长文本；CLI 失败、超时或配额耗尽时静默降级，用户仍可选择直接去知乎搜索。

## Requirements

### Requirement: 基于官方 CLI 的关键词检索

系统 SHALL 在分析完成后使用「具体场景关键词提取」产出的 `used_keyword`，通过 `subprocess` 以 argv 列表、`shell=False` 执行官方 Zhihu CLI。系统 MUST NOT 在应用内裸写 HTTP 请求调用知乎搜索接口。命令 SHALL 为 `<可执行文件> search zhihu --query <keyword> --count <数量>`；可执行文件路径读取 `ZHIHU_CLI_COMMAND`，为空时回退 `zhihu-cli` 并记录警告；数量范围 1–10、默认 5。CLI 每日调用不得超过配置额度（默认 5000），单次执行超时 3 秒。系统 MUST NOT 把抽象词作为 `--query`。

#### Scenario: 成功执行 CLI 并解析索引

- **GIVEN** 提取出的关键词为「冷暴力」
- **WHEN** 后端通过 `subprocess` 执行 CLI 搜索命令
- **THEN** 系统 SHALL 获取前 3–5 条搜索结果
- **AND** 只提取 `author_name`、`question_title`、`answer_url`
- **AND** CLI 的原始长文本字段（如 `ContentText`、`Summary`）MUST 被丢弃，绝不传给前端

#### Scenario: 没有可提取关键词

- **GIVEN** 分析结果没有命中任何具体关键词
- **WHEN** 系统准备检索
- **THEN** 系统 MUST NOT 执行 CLI
- **AND** `used_keyword` SHALL 为 `null`
- **AND** `anchor_indexes` SHALL 为空

#### Scenario: 不绕过官方 CLI

- **GIVEN** 后端需要检索知乎
- **WHEN** 执行锚点检索
- **THEN** 系统 SHALL 只通过 CLI 子进程获取数据
- **AND** MUST NOT 在 FastAPI 进程内直接向知乎搜索端点发起 HTTP 请求

#### Scenario: 抽象词不进入 CLI

- **GIVEN** 分析结果只包含「边界不清」等抽象标签，没有具体行为
- **WHEN** 系统准备检索
- **THEN** 系统 MUST NOT 执行 CLI
- **AND** `used_keyword` SHALL 为 `null`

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

### Requirement: CLI 失败、超时与配额降级

当 CLI 未安装、未配置凭证、返回非 0 状态、执行超过 3 秒、每日配额耗尽或输出无法解析时，系统 SHALL 记录不含 stdout/stderr 与关键词的警告日志，返回空索引列表，并保持分析响应为 200，不阻塞主流程。

#### Scenario: CLI 执行失败或超时时的静默降级

- **GIVEN** CLI 执行报错、超时或返回非 0 状态码
- **WHEN** 后端捕获到该异常
- **THEN** 系统 SHALL 记录警告日志
- **AND** `anchor_indexes` SHALL 为空
- **AND** 分析结果的其他字段 SHALL 正常返回
- **AND** 前端 SHALL 展示兜底文案与知乎直接搜索入口

#### Scenario: 每日调用额度耗尽

- **GIVEN** 当日 CLI 调用已达到配置额度
- **WHEN** 新的分析完成
- **THEN** 系统 MUST NOT 再执行 CLI
- **AND** `anchor_indexes` SHALL 为空
- **AND** 分析主流程 SHALL 不受影响

### Requirement: 纯索引锚点面板与唯一出口

前端锚点面板 SHALL 仅展示 CLI 提取的索引信息：`@答主昵称`、`《问题标题》`与前端生成的场景标签。面板 MUST NOT 展示任何回答正文、摘要或连续原文片段。每张索引卡片唯一交互出口 SHALL 是「去知乎看看完整经历」，点击使用 `window.open(answer_url, '_blank')` 打开原帖；MUST NOT 在当前页面嵌入知乎内容。

#### Scenario: 渲染纯索引锚点面板

- **GIVEN** 后端返回合法索引（`author_name`、`question_title`、`answer_url`）
- **WHEN** 前端渲染锚点面板
- **THEN** 面板 SHALL 显示 `@答主昵称`、`《问题标题》`及前端生成的场景标签
- **AND** 面板 MUST NOT 包含任何来自知乎的正文或摘要片段
- **AND** 每张卡片 SHALL 只有一个「去知乎看看完整经历」按钮

#### Scenario: 点击跳转知乎原帖

- **GIVEN** 用户点击「去知乎看看完整经历」
- **WHEN** 触发点击事件
- **THEN** 浏览器 SHALL 通过 `window.open(answer_url, '_blank')` 打开原帖
- **AND** MUST NOT 在当前页面加载或嵌入知乎内容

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

### Requirement: 检索词契约

`OkResponse` SHALL 包含 `used_keyword: str | None`。后端执行 CLI 时，`used_keyword` MUST 等于实际传给 `--query` 的字符串；因没有具体关键词或每日配额耗尽而未执行 CLI 时，`used_keyword` MUST 为 `null`。前端空态 MUST 以 `used_keyword` 为唯一检索词来源。

#### Scenario: 执行 CLI 时记录实际检索词

- **GIVEN** 后端选择「同事 抢功」并调用 CLI
- **WHEN** 返回分析响应
- **THEN** `used_keyword` SHALL 为「同事 抢功」
- **AND** 该值 MUST 与传给 `--query` 的字符串完全一致

#### Scenario: 没有关键词时不伪造检索词

- **GIVEN** 提取结果为空
- **WHEN** 返回分析响应
- **THEN** `used_keyword` SHALL 为 `null`

#### Scenario: 配额耗尽时不伪造检索词

- **GIVEN** 当日配额已耗尽
- **WHEN** 返回分析响应
- **THEN** CLI MUST NOT 被调用
- **AND** `used_keyword` SHALL 为 `null`

#### Scenario: CLI 失败时保留实际检索词

- **GIVEN** 后端已用「父母 贬低」调用 CLI，但 CLI 超时
- **WHEN** 返回分析响应
- **THEN** `used_keyword` SHALL 仍为「父母 贬低」
- **AND** `anchor_indexes` SHALL 为空

### Requirement: 关键词召回验收

系统 SHALL 提供默认跳过的真实 CLI 召回验收，覆盖「男朋友 不回消息」「同事 抢功」「父母 贬低」三个场景。只有显式设置 `ZHIHU_CLI_LIVE=1` 时才调用真实 CLI；开启后每个场景 SHALL 至少返回 1 条 `ContentType == "Answer"` 的合法索引。该验收会消耗 CLI 配额，MUST NOT 进入默认 CI。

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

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

当 CLI 未安装、未配置凭证、返回非 0 状态、执行超过 3 秒、输出无法解析或语义重排发生技术异常时，系统 SHALL 记录不含 stdout/stderr 与关键词的警告日志，返回空索引并设置 `anchor_status=error`，同时保持分析响应为 200，不阻塞主流程。每日配额耗尽时系统 MUST NOT 调用 CLI，返回 `anchor_status=no_match`，不视为技术异常。

#### Scenario: CLI 执行失败或超时时的静默降级

- **GIVEN** CLI 执行报错、超时或返回非 0 状态码
- **WHEN** 后端捕获到该异常
- **THEN** 系统 SHALL 记录警告日志
- **AND** `anchor_status` SHALL 为 `error`
- **AND** `anchor_indexes` SHALL 为空
- **AND** 分析结果的其他字段 SHALL 正常返回
- **AND** 前端 SHALL 展示固定善意降级文案，不展示错误码或红色警告

#### Scenario: 每日调用额度耗尽

- **GIVEN** 当日 CLI 调用已达到配置额度
- **WHEN** 新的分析完成
- **THEN** 系统 MUST NOT 再执行 CLI
- **AND** `anchor_status` SHALL 为 `no_match`
- **AND** `anchor_indexes` SHALL 为空
- **AND** 分析主流程 SHALL 不受影响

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

### Requirement: 前端标签与空态直搜

前端 SHALL 根据后端 `anchor_keywords` 自行生成场景标签，MUST NOT 直接使用 CLI 返回的原始 `Title` 或 `ContentText`。当 `anchor_indexes` 为空时，前端 SHALL 根据 `anchor_status` 渲染：`needs_relationship` 只显示「补充关系后再匹配」，不提供直搜入口；`no_match` 显示「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」并提供高亮话题推荐按钮，`used_keyword` 存在时才弱化展示直搜链接；`error` 显示固定的加粗善意降级文案，不显示错误码、红色警告或直搜。

#### Scenario: 基于关键词生成标签

- **GIVEN** 后端关键词为「冷暴力」和「不回消息」
- **WHEN** 前端渲染索引面板
- **THEN** 前端 SHALL 展示系统生成的标签（如「冷暴力 · 沟通中断」「回应缺失」）
- **AND** MUST NOT 直接将 CLI 原始 `Title` 或 `ContentText` 当作标签

#### Scenario: 空列表的直搜兜底

- **GIVEN** 后端成功返回，但 `anchor_indexes=[]`，`anchor_status=no_match`
- **WHEN** 结果页渲染锚点区域
- **THEN** 页面 SHALL 显示「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」
- **AND** SHALL 提供高亮话题推荐按钮
- **AND** 若 `used_keyword` 非空，直搜链接 SHALL 以次级样式展示
- **AND** 若 `used_keyword` 为空，MUST NOT 展示直搜链接

#### Scenario: used_keyword 为空时的空态

- **GIVEN** `anchor_indexes` 为空，`anchor_status=no_match` 且 `used_keyword=null`
- **WHEN** 结果页渲染锚点区域
- **THEN** 页面 SHALL 显示「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」
- **AND** SHALL 提供高亮话题推荐按钮
- **AND** MUST NOT 展示直搜链接

#### Scenario: used_keyword 优先于 anchor_keywords

- **GIVEN** `anchor_keywords` 为 `["冷暴力"]`，`used_keyword` 为「同事 抢功」，`anchor_indexes` 为空
- **WHEN** 结果页渲染次级直搜链接
- **THEN** 链接 SHALL 使用「同事 抢功」
- **AND** MUST NOT 使用 `anchor_keywords[0]` 替换显示

#### Scenario: 检索异常的善意降级

- **GIVEN** 后端返回 `anchor_status=error`
- **WHEN** 结果页渲染锚点区域
- **THEN** 面板 MUST NOT 展示错误代码或红色警告
- **AND** 面板 SHALL 加粗展示：
  「暂时无法连接真实世界。
  但在向外寻找答案之前，请先看看镜子里的自己。
  因为别人的经历只是参考，而你对自己诚实的觉察，才是改变这一切的起点。」
- **AND** 面板 MUST NOT 展示直搜按钮
- **AND** 下方事实层与行动卡 SHALL 正常渲染

#### Scenario: 关系缺失时不提供直搜

- **GIVEN** `anchor_status=needs_relationship` 且 `used_keyword=null`
- **WHEN** 结果页渲染
- **THEN** 页面 SHALL 显示「补充关系后再匹配」
- **AND** MUST NOT 显示任何知乎直搜按钮
- **AND** 用户 SHALL 能在当前结果页补充关系并触发重匹配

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

`OkResponse` SHALL 包含 `anchor_status`，取值为 `matched`、`no_match`、`needs_relationship`、`error`。当 `relationship_type=unknown` 时，系统 SHALL 设置 `anchor_status=needs_relationship`、`used_keyword=null`、`anchor_keywords=[]`、`anchor_indexes=[]`，且 MUST NOT 调用 CLI。技术异常时 SHALL 使用 `error`；关系已知且成功检索但无匹配时 SHALL 使用 `no_match`。

#### Scenario: 未知关系返回 needs_relationship

- **GIVEN** 用户选择「不确定」
- **WHEN** 分析响应生成
- **THEN** `anchor_status` SHALL 为 `needs_relationship`
- **AND** `used_keyword` SHALL 为 `null`
- **AND** `anchor_keywords` SHALL 为空
- **AND** `anchor_indexes` SHALL 为空
- **AND** CLI MUST NOT 被调用

#### Scenario: 已知关系无匹配

- **GIVEN** 关系已知且 CLI/重排成功但没有保留候选
- **WHEN** 分析响应生成
- **THEN** `anchor_status` SHALL 为 `no_match`
- **AND** `used_keyword` SHALL 保留实际查询词

#### Scenario: 技术异常返回 error

- **GIVEN** CLI 或重排发生超时、非 0 退出或不可解析输出
- **WHEN** 分析响应生成
- **THEN** `anchor_status` SHALL 为 `error`
- **AND** `anchor_indexes` SHALL 为空
- **AND** 分析响应 MUST NOT 变成 5xx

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

### Requirement: 锚点空态的极简线稿

当锚点检索结果为空且状态为 `no_match` 时，入口区 SHALL 展示望远镜的极简线稿插画，搭配「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」插画 SHALL 为装饰元素，不替代文字、人物或 AI 人格，也不添加新的出口。

#### Scenario: 空态望远镜插画

- **GIVEN** `anchor_status=no_match`
- **WHEN** 用户渲染空态
- **THEN** 入口区 SHALL 展示望远镜线稿图标
- **AND** 空态 SHALL 使用固定主句「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」
- **AND** 望远镜图标 MUST 使用 `aria-hidden="true"`，文字语义不得依赖插画
- **AND** MUST NOT 使用机器人、人物、笑脸或卡通 AI 人格替代望远镜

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

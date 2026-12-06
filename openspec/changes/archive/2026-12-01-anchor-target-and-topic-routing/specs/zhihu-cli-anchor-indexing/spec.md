# Spec Delta

## MODIFIED Requirements

### Requirement: 具体场景关键词提取

系统 SHALL 从同一条事实文本中识别主体与具体行为，生成 1–3 个检索词。请求提供 `relationship_subject` 时，系统 SHALL 使用该主体替代事实中的代词；否则从事实中识别主体。能识别主体时输出 `<主体> <行为>`，否则输出 `<行为>`。系统 SHALL 同时识别债务/金钱冲突与职场功劳冲突：存在借入/欠款与未还/催还信号时生成「借钱不还」，存在成果归属与冒领/抢占信号时生成「抢功」。查询主体 SHALL 使用规范化查询主体：`好朋友`→`朋友`、`老员工`→`同事`，其他显式主体保留原词。结果 MUST NOT 包含 `边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词；没有具体行为时 SHALL 返回空列表。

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

## ADDED Requirements

### Requirement: 锚点话题推荐

`OkResponse` 与 `AnchorRematchResponse` SHALL 包含可选的 `anchor_topic`，取值为 `romantic`、`family`、`work`、`friend`、`stranger`、`general`。前端空态 SHALL 根据 `anchor_topic` 展示对应话题标签与知乎搜索 URL，MUST NOT 固定使用「亲密关系与沟通」。`needs_relationship`、`unknown` 或 `error` 时 `anchor_topic` SHALL 为 `null`，空态不展示话题入口；旧缓存缺少该字段时 SHALL 回退为 `general`。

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

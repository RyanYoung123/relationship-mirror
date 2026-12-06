# Spec Delta

## MODIFIED Requirements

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
- **AND** SHALL 提供高亮的「亲密关系与沟通」知乎话题推荐按钮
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

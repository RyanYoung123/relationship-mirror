# zhihu-content-sync Specification

## Purpose
以开发者本地离线脚本的方式，从用户困境关键词动态发现真实参照，并安全接入知乎开放平台内容：凭证只来自环境变量，数据经过清洗后成为前端可用的静态锚点文件，失败时保留已有数据而不影响 Demo。

## Requirements

### Requirement: 环境变量鉴权与安全失败

同步脚本 SHALL 仅从环境变量 `ZHIHU_ACCESS_SECRET` 读取知乎 Access Secret，MUST NOT 将真实密钥写入源代码、测试夹具或提交到仓库。凭证为空时，脚本 SHALL 在发起任何网络请求前终止，并输出固定错误。

#### Scenario: 环境变量缺失时的安全失败

- **GIVEN** 运行数据同步脚本时，本地环境变量 `ZHIHU_ACCESS_SECRET` 为空
- **WHEN** 脚本尝试调用知乎 API
- **THEN** 脚本 SHALL 立即终止执行，并以非零状态退出
- **AND** 控制台 SHALL 输出：「[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。」
- **AND** MUST NOT 发起任何网络请求

#### Scenario: 携带 Bearer Token 成功请求

- **GIVEN** 环境变量中已配置有效的 Access Secret，且提供了目标问题链接或问题 ID
- **WHEN** 脚本发起请求
- **THEN** 请求 Header 中 SHALL 包含 `Authorization: Bearer <Secret>`
- **AND** 请求 Header 中 SHALL 包含 `X-Request-Timestamp: <秒级 UNIX 时间戳>`
- **AND** 查询参数 SHALL 包含 `Limit=5`
- **AND** 若提供 `QuestionId`，目标 URL SHALL 为 `https://developer.zhihu.com/api/v1/content/question_answers?QuestionId=<目标问题ID>&Limit=5`
- **AND** 否则目标 URL SHALL 为 `https://developer.zhihu.com/api/v1/content/question_answers?QuestionUrl=<目标问题链接>&Limit=5`
- **AND** 两者同时提供时，Demo SHALL 优先使用 `QuestionId`
- **AND** `QuestionUrl` SHALL 经过 URL 编码

#### Scenario: 目标问题链接缺失时的安全失败

- **GIVEN** 未通过 `--question-url` 或 `ZHIHU_QUESTION_URL` 提供目标问题链接
- **WHEN** 脚本启动
- **THEN** 脚本 SHALL 立即终止并输出明确错误
- **AND** MUST NOT 发起任何网络请求

### Requirement: 字段映射与清洗

脚本 SHALL 从知乎响应中读取 `Items` 或 `Data` 数组，取前 3 条回答，并将其转换为扁平锚点记录。`content` SHALL 去除 HTML 标签、还原 HTML 实体、压缩连续空白，并截断到最多 300 个字符。

#### Scenario: 成功解析并清洗回答数据

- **GIVEN** 知乎 API 返回 HTTP 200，响应包含 `Items`（或 `Data`）数组
- **WHEN** 脚本遍历返回结果
- **THEN** 脚本 SHALL 提取前 3 条回答
- **AND** `author_name` SHALL 取自 `Author.Name`
- **AND** `post_url` SHALL 取自 `Url`
- **AND** `content` SHALL 取自 `Content`，去除 HTML 标签并截断到最多 300 字
- **AND** `is_consult_open` SHALL 默认为 `false`
- **AND** `consult_url` SHALL 默认为空字符串
- **AND** 脚本 MUST NOT 将任何条目标记为 `licensed`
- **AND** 最终数据 SHALL 以 UTF-8 JSON 写入 `data/anchor_library.json`

### Requirement: API 异常与 Demo 兜底

当知乎 API 返回 401、403、429 或发生网络/SSL 异常时，脚本 SHALL 打印对应的明确提示并以本地已有数据继续 Demo，MUST NOT 覆盖、截断或清空已有的 `data/anchor_library.json`。写入成功时 SHALL 使用临时文件加原子替换，避免半写文件。

#### Scenario: 凭证无效或无权限

- **GIVEN** 知乎 API 返回 HTTP 401（Unauthorized）或 403（Forbidden）
- **WHEN** 脚本捕获到该响应
- **THEN** 脚本 SHALL 打印：「API Key 无效或额度耗尽」
- **AND** 脚本 MUST NOT 覆盖或清空已有的 `data/anchor_library.json`
- **AND** 脚本 SHALL 以成功状态退出，保证 Demo 流程不中断

#### Scenario: API 额度耗尽时的兜底

- **GIVEN** 知乎 API 返回 HTTP 429（Too Many Requests）
- **WHEN** 脚本捕获到该异常
- **THEN** 脚本 SHALL 打印：「[警告] API 调用受限，请检查额度。将使用本地已有的数据文件。」
- **AND** 脚本 MUST NOT 覆盖或清空已有的 `data/anchor_library.json`
- **AND** 脚本 SHALL 以成功状态退出，保证 Demo 流程不中断

#### Scenario: SSL 校验失败时的本地开关

- **GIVEN** 本地网络或代理导致 SSL 证书校验失败
- **WHEN** 脚本捕获到 `requests.exceptions.SSLError`
- **THEN** 脚本 SHALL 提示 SSL 校验失败，并说明本地测试可加 `--insecure` 关闭校验
- **AND** 使用 `--insecure` 时 SHALL 以 `verify=False` 发起请求，默认仍启用校验

#### Scenario: 网络异常时的兜底

- **GIVEN** 请求超时或无法建立连接
- **WHEN** 脚本捕获到网络异常
- **THEN** 脚本 SHALL 打印警告并保留已有数据文件
- **AND** MUST NOT 让前端或 Demo 因同步失败而崩溃

### Requirement: 离线同步边界

知乎 API MUST NOT 出现在 FastAPI 的请求处理路径中。同步脚本只由开发者显式运行，应用运行时 SHALL 只读取本地 JSON 锚点文件。

#### Scenario: 分析请求不访问知乎

- **GIVEN** FastAPI 正在处理一次关系分析请求
- **WHEN** 请求执行事实、解读或行动阶段
- **THEN** 系统 MUST NOT 向 `developer.zhihu.com` 发起任何请求
- **AND** 锚点 SHALL 只来自本地静态文件

### Requirement: 基于关键词搜索的动态 Question 发现

系统 SHALL 提供 `zhihu_search(keyword, count=5)`，以 Bearer 鉴权调用 `GET https://developer.zhihu.com/api/v1/content/zhihu_search?Query=<keyword>&Count=5`，从返回 `Items` 的 `Url` 中用正则 `question/(\d+)/answer` 解析 Question ID，去重并最多返回 3 个。

#### Scenario: 搜索并解析 Question ID

- **GIVEN** 传入关键词「冷暴力」
- **WHEN** 调用 `zhihu_search`，搜索接口返回多个带 `Url` 的 `Items`
- **THEN** 系统 SHALL 从每条 `Url` 中用 `question/(\d+)/answer` 解析 Question ID
- **AND** 返回的 ID 列表 SHALL 去重且保持首次出现顺序
- **AND** 列表长度 MUST NOT 超过 3

#### Scenario: 搜索无匹配结果

- **GIVEN** 搜索接口返回空 `Items` 或所有 `Url` 都不匹配问题格式
- **WHEN** 调用 `zhihu_search`
- **THEN** 系统 SHALL 返回空列表
- **AND** 不得编造 Question ID

### Requirement: 搜索模式与问题模式的协同

脚本 SHALL 支持 `--question-id`、`--question-url` 与 `--keyword` 三种输入，至少提供其一。`--keyword` 与 `--question-id` / `--question-url` 互斥；`--question-id` 与 `--question-url` 可同时提供，此时优先使用 `QuestionId`。`--keyword` 模式先发现最多 3 个 Question ID，再按顺序调用 `question_answers?QuestionUrl=https://www.zhihu.com/question/<id>`，聚合去重后的前 3 条回答；单个 ID 失败时继续下一个。搜索返回空、URL 解析失败或 429/403 时，若 `ZHIHU_QUESTION_ID` 已配置，脚本 SHALL 打印警告并回退直接拉取该 ID；未配置时保留旧文件。

#### Scenario: 关键词模式端到端

- **GIVEN** 运行 `python scripts/fetch_zhihu_anchors.py --keyword "冷暴力"`
- **WHEN** 搜索发现 Question ID 为 `123456789`
- **THEN** 系统 SHALL 自动调用 `question_answers?QuestionUrl=https://www.zhihu.com/question/123456789`
- **AND** 提取前 3 条回答，映射为 `data/anchor_library.json` 的扁平格式
- **AND** 输出成功后 SHALL 打印「生成成功」

#### Scenario: 多个 Question ID 的聚合

- **GIVEN** 搜索返回 3 个不同的 Question ID
- **WHEN** 脚本逐个拉取回答
- **THEN** 系统 SHALL 按 ID 顺序聚合回答，按 `post_url` 去重
- **AND** 最终只保留前 3 条
- **AND** 某个 ID 拉取失败时 SHALL 继续尝试下一个，而不是立即终止

#### Scenario: 模式互斥与缺失目标

- **GIVEN** 用户同时传入 `--keyword` 与 `--question-id`，或三者都未提供
- **WHEN** 脚本解析参数
- **THEN** 脚本 SHALL 报错并终止，且不发起任何网络请求

#### Scenario: 搜索失败时的 ID 回退

- **GIVEN** 搜索返回空、所有 URL 都无法解析，或搜索接口返回 429/403，且 `ZHIHU_QUESTION_ID` 已配置
- **WHEN** 关键词模式检测到搜索失败
- **THEN** 脚本 SHALL 打印回退警告
- **AND** SHALL 使用 `ZHIHU_QUESTION_ID` 直接调用 `question_answers`
- **AND** 成功时 SHALL 写入 `data/anchor_library.json` 并打印「生成成功」

#### Scenario: 搜索失败且没有回退 ID

- **GIVEN** 搜索失败，且 `ZHIHU_QUESTION_ID` 未配置
- **WHEN** 脚本尝试回退
- **THEN** 脚本 SHALL 打印警告
- **AND** MUST NOT 覆盖或清空已有的 `data/anchor_library.json`

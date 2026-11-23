# zhihu-cli-anchor-indexing Specification

## Purpose
在分析完成后通过官方 Zhihu CLI 获取真实经历索引，只把答主、问题标题与回答链接交给前端，不保存或展示长文本；CLI 失败、超时或配额耗尽时静默降级，用户仍可选择直接去知乎搜索。

## Requirements

### Requirement: 基于官方 CLI 的关键词检索

系统 SHALL 在分析完成后用确定性映射提取 1–3 个关键词，并通过 `subprocess` 以 argv 列表、`shell=False` 执行官方 Zhihu CLI。系统 MUST NOT 在应用内裸写 HTTP 请求调用知乎搜索接口。命令 SHALL 为 `<可执行文件> search zhihu --query <keyword> --count <数量>`；可执行文件路径读取 `ZHIHU_CLI_COMMAND`，为空时回退 `zhihu-cli` 并记录警告；数量范围 1–10、默认 5。CLI 每日调用不得超过配置额度（默认 5000），单次执行超时 3 秒。

#### Scenario: 成功执行 CLI 并解析索引

- **GIVEN** 提取出的关键词为「冷暴力」
- **WHEN** 后端通过 `subprocess` 执行 CLI 搜索命令
- **THEN** 系统 SHALL 获取前 3–5 条搜索结果
- **AND** 只提取 `author_name`、`question_title`、`answer_url`
- **AND** CLI 的原始长文本字段（如 `Content`、`Summary`）MUST 被丢弃，绝不传给前端

#### Scenario: 没有可提取关键词

- **GIVEN** 分析结果没有命中任何关键词映射
- **WHEN** 系统准备检索
- **THEN** 系统 MUST NOT 执行 CLI
- **AND** `anchor_indexes` SHALL 为空

#### Scenario: 不绕过官方 CLI

- **GIVEN** 后端需要检索知乎
- **WHEN** 执行锚点检索
- **THEN** 系统 SHALL 只通过 CLI 子进程获取数据
- **AND** MUST NOT 在 FastAPI 进程内直接向知乎搜索端点发起 HTTP 请求

### Requirement: CLI 输出清洗与索引最小化

系统 SHALL 只保留 `author_name`、`question_title`、`answer_url` 三个字段，最多 5 条；MUST DISCARD `Content`、`Summary`、HTML 正文和任何连续长文本；MUST NOT 持久化 CLI 输出或把 stdout/stderr 写入日志。

#### Scenario: 丢弃长文本

- **GIVEN** CLI 输出包含 `Author.Name`、`Title`、`Url`、`Summary` 与 `Content`
- **WHEN** 后端解析 CLI 输出
- **THEN** `anchor_indexes` 只包含三个索引字段
- **AND** API 响应、日志与存储中 MUST NOT 出现 `Summary` 或 `Content`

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

前端 SHALL 根据后端 `anchor_keywords` 自行生成场景标签，MUST NOT 直接使用 CLI 返回的原始 `Title` 或 `Summary`。当 `anchor_indexes` 为空时，前端 SHALL 展示「暂时没有找到完全匹配的经历。[去知乎直接搜索‘{keyword}’]」，其中 `{keyword}` 为第一个关键词；点击后打开知乎搜索页。

#### Scenario: 基于关键词生成标签

- **GIVEN** 后端关键词为「冷暴力」和「不回消息」
- **WHEN** 前端渲染索引面板
- **THEN** 前端 SHALL 展示系统生成的标签（如「冷暴力 · 沟通中断」「回应缺失」）
- **AND** MUST NOT 直接将 CLI 原始 `Title` 或 `Summary` 当作标签

#### Scenario: 空列表的直搜兜底

- **GIVEN** `anchor_indexes` 为空
- **WHEN** 结果页渲染
- **THEN** 页面 SHALL 展示「暂时没有找到完全匹配的经历。[去知乎直接搜索‘冷暴力’]」
- **AND** 点击该入口 SHALL 在新标签页打开知乎搜索页
- **AND** MUST NOT 展示伪造锚点或嵌入知乎内容

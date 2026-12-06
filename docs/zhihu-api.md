# 知乎 CLI 索引检索

本项目通过**官方知乎 CLI**获取真实经历索引，不在 FastAPI 进程内直接请求知乎 API，也不保存回答正文。

## 1. 命令格式

本地 CLI 的实际语法（已用 `zhihu-cli --help` 确认）：

```text
<可执行文件> search zhihu --query <关键词> --count <数量>
```

示例：

```text
C:\Users\luffy\AppData\Local\ZhihuCLI\current\zhihu-cli.exe search zhihu --query 冷暴力 --count 5
```

后端使用 argv 列表与 `shell=False`，关键词始终作为单个参数传入。

## 2. 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ZHIHU_CLI_COMMAND` | 空，回退 `zhihu-cli` | CLI 可执行文件路径；为空时记录警告 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | `3` | 单次执行超时 |
| `ZHIHU_CLI_DAILY_QUOTA` | `5000` | 每日调用上限，UTC 跨日重置 |
| `ZHIHU_CLI_LIMIT` | `5` | 结果数量，1–10 |
| `MIRROR_ANCHOR_RERANK_ENABLED` | `true` | 是否执行语义重排 |
| `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` | `5` | 单次重排超时 |

`.env.example` 只提供占位配置。鉴权由 CLI 自己管理，**不要把 Access Secret 写入仓库**。

## 3. 调用时机

1. 分析前确定关系上下文：`relationship_type` 与 `relationship_subject`。
2. 关系为 `unknown` 时不调用 CLI，直接返回 `anchor_status=needs_relationship`。
3. 关系已知时，从事实中提取 1–3 个具体的主体 + 行为词；主体优先使用 `relationship_subject`。
4. 只取第一个词作为 `used_keyword` 执行一次 CLI，避免一次分析消耗多次额度。
5. 解析 `ContentType == "Answer"` 的候选，保留 `Title` / `ContentText` 供内部重排。
6. 执行一次批量语义重排，只保留关系类型和冲突性质都匹配的候选。
7. 将 `anchor_status`、`anchor_keywords`、`used_keyword` 与 `anchor_indexes` 放入分析响应。

没有具体关键词或配额耗尽时不调用 CLI，`used_keyword = null`、`anchor_status=no_match`；CLI 失败时若已经发送过查询，`used_keyword` 仍保留实际词，`anchor_status=error`。语义重排失败或超时时，`anchor_indexes` 为空、`anchor_status=error`，分析仍返回 200。

### 3.1 关系上下文与重匹配

- 显式关系（男朋友/同事/父母等）直接使用；只有「他/她」时返回 `needs_relationship`，前端选择后再分析。
- 「不确定」跳过 CLI，无直搜；结果页显示「补充关系后再匹配」。
- 「其他」输入具体关系；先做确定性大类映射，未命中且未选大类时为 `unknown`。
- `POST /api/anchors/rematch` 只重跑关键词、CLI 与 rerank，不重跑三次分析 LLM；每个 `analysis_id` 最多 2 次。

## 4. 输出清洗

CLI 的 stdout 约定为 UTF-8 JSON，真实搜索响应形如 `Data.Items[]`。后端只读取索引字段：

- `author_name`：优先取 `AuthorName`，兼容 `author_name` / `Author.Name` / `author.name`；去 HTML、压缩空白、截断 64 字符。
- `question_title`：取 `Title` / `question_title`；去 HTML、压缩空白、截断 200 字符。
- `answer_url`：取 `Url` / `answer_url`；必须是 `http(s)` 且主机为 `zhihu.com`。

只保留 `ContentType == "Answer"`（大小写不敏感）；Article 与缺少 `ContentType` 的条目跳过。`Title` / `ContentText` 只允许在内存中供语义重排使用，重排完成后立即丢弃。以下内容绝不进入 API 响应、日志或存储：

- `ContentText`
- `Content`
- `Summary`
- HTML 正文
- 任何连续原文片段

最多保留 5 条，跳过缺字段、非知乎链接与重复链接。

### 4.1 语义重排

候选会按关系类型与冲突性质做双轴判断，只有两者都匹配才保留。用户关系类型优先使用请求中的显式 `relationship_type`，不再从「他/她」推断。重排使用一次批量 LLM 调用，默认 5 秒超时；失败、超时或不确定时返回空索引。固定枚举与“表面匹配 / 内核匹配”定义见 [`anchors.md`](anchors.md)。

## 5. 失败与降级

| 场景 | 行为 |
| --- | --- |
| `ZHIHU_CLI_COMMAND` 为空 | 回退 `zhihu-cli` 并记录警告 |
| CLI 不存在 / 不可执行 | 记录异常类型，返回空索引、`error` |
| 非 0 退出码 | 记录异常类型，返回空索引、`error` |
| 超过 3 秒 | 记录异常类型，返回空索引、`error` |
| 输出不可解析 | 记录异常类型，返回空索引、`error` |
| 语义重排失败 / 超时 | 返回空索引、`error` |
| 每日配额耗尽 | 不再执行 CLI，返回空索引、`no_match` |
| 没有具体关键词 | 不执行 CLI，`used_keyword=null`、`no_match` |
| 成功但没有候选 | 返回空索引、`no_match` |
| `relationship_type=unknown` | 不执行 CLI，返回 `needs_relationship` |
| rematch 超过 2 次 | 不执行 CLI，返回 429 |

以上情况分析接口仍返回 200，其他字段不受影响。`needs_relationship` 时前端只显示「补充关系后再匹配」；`no_match` 显示话题推荐，`used_keyword` 非空时才展示次级直搜；`error` 显示固定加粗善意降级，不展示错误码、红色警告或直搜。

## 6. 隐私

- 只向 CLI 发送具体的主体 + 行为词，不发送原始 `facts` / `thoughts`。
- 语义重排只发送已清洗 facts 与候选 `Title` / `ContentText`，不发送原始 `thoughts`。
- 不持久化 CLI 输出，不缓存搜索结果；重排完成后立即丢弃候选摘要。
- 日志不记录关键词、stdout、stderr、`ContentText`、`Summary` 或 `Content`。
- 前端不嵌入知乎内容，只在用户点击时打开原帖或搜索页。

## 7. 验证

```bash
uv run pytest tests/test_zhihu_cli.py tests/test_cli_quota.py \
  tests/test_anchor_index.py tests/test_anchor_rerank.py -q
```

真实召回验收：

```powershell
$env:ZHIHU_CLI_LIVE="1"
uv run pytest tests/test_zhihu_cli_live.py -q
```

该测试会为「男朋友 不回消息」「同事 抢功」「父母 贬低」各执行一次真实搜索，消耗 CLI 配额；默认测试套件跳过。

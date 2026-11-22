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

`.env.example` 只提供占位配置。鉴权由 CLI 自己管理，**不要把 Access Secret 写入仓库**。

## 3. 调用时机

1. 分析流水线完成三次模型调用后，从场景标签与事实中提取 1–3 个关键词。
2. 只取第一个关键词执行一次 CLI，避免一次分析消耗多次额度。
3. 清洗结果，只保留 `author_name`、`question_title`、`answer_url`。
4. 将 `anchor_keywords` 与 `anchor_indexes` 放入分析响应。

没有关键词、配额耗尽或 CLI 失败时，不阻塞分析，返回空索引。

## 4. 输出清洗

CLI 的 stdout 约定为 JSON，兼容数组与 `items` / `data` / `results` / `answers` 包装。后端只读取索引字段：

- `author_name`：去 HTML、压缩空白、截断 64 字符。
- `question_title`：去 HTML、压缩空白、截断 200 字符。
- `answer_url`：必须是 `http(s)` 且主机为 `zhihu.com`。

以下内容会被丢弃，绝不进入 API 响应、日志或存储：

- `Content`
- `Summary`
- HTML 正文
- 任何连续原文片段

最多保留 5 条，跳过缺字段、非知乎链接与重复链接。

## 5. 失败与降级

| 场景 | 行为 |
| --- | --- |
| `ZHIHU_CLI_COMMAND` 为空 | 回退 `zhihu-cli` 并记录警告 |
| CLI 不存在 / 不可执行 | 记录警告，返回空索引 |
| 非 0 退出码 | 记录返回码，返回空索引 |
| 超过 3 秒 | 记录超时，返回空索引 |
| 输出不可解析 | 记录警告，返回空索引 |
| 每日配额耗尽 | 不再执行 CLI，返回空索引 |

以上情况分析接口仍返回 200，其他字段不受影响。前端展示固定兜底文案并提供知乎直搜入口。

## 6. 隐私

- 只向 CLI 发送确定性关键词，不发送原始 `facts` / `thoughts`。
- 不持久化 CLI 输出，不缓存搜索结果。
- 日志不记录关键词、stdout、stderr、`Summary` 或 `Content`。
- 前端不嵌入知乎内容，只在用户点击时打开原帖或搜索页。

## 7. 验证

```bash
uv run pytest tests/test_zhihu_cli.py tests/test_cli_quota.py tests/test_anchor_index.py -q
```

真实调用会消耗平台额度，自动化测试使用 fake CLI；如需本机联调，先运行一次 `zhihu-cli --help` 确认路径，再用单个关键词手动执行。

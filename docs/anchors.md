# 锚点索引：CLI 检索、合规展示与空态

「照见 / Mirror」不再内置静态答主经历，也不保存或展示回答正文。分析完成后，后端从场景标签与事实中提取关键词，通过**官方知乎 CLI**检索，只把可跳转的索引元数据交给前端。

## 1. 数据流

```text
分析完成
  → 确定性关键词提取（最多 3 个）
  → 官方 CLI：search zhihu --query <主关键词> --count 5
  → 清洗：只保留 author_name / question_title / answer_url
  → API：anchor_keywords + anchor_indexes
  → 前端：@作者 + 《问题标题》 + 前端生成的场景标签
  → 用户点击「去知乎看看完整经历」跳到原帖
```

- 只使用主关键词执行一次 CLI；其他关键词只用于前端标签。
- 原始事实与想法不会进入 CLI 参数。
- 没有命中关键词时不调用 CLI，直接返回空索引。

## 2. 索引字段

| 字段 | 说明 |
| --- | --- |
| `author_name` | 答主昵称 |
| `question_title` | 问题标题 |
| `answer_url` | 知乎回答链接，必须是 `http(s)` 且主机为 `zhihu.com` |

`Content`、`Summary`、HTML 正文、发布时间、赞同数、授权状态与咨询信息都不会进入 API 响应、日志或存储。清洗最多保留 5 条，并跳过缺字段、非知乎链接与重复链接。

## 3. 配置

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ZHIHU_CLI_COMMAND` | 空，回退 `zhihu-cli` | CLI 可执行文件路径 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | `3` | 单次执行超时 |
| `ZHIHU_CLI_DAILY_QUOTA` | `5000` | 每日调用上限，UTC 跨日重置 |
| `ZHIHU_CLI_LIMIT` | `5` | `--count` 参数，范围 1–10；输出最多 5 条 |

鉴权由 CLI 自己管理。应用不读取知乎 Access Secret，也不在 FastAPI 内直接发知乎 HTTP 请求。

## 4. 失败与降级

以下情况都会记录警告并返回空索引，分析主流程仍返回 200：

- CLI 未安装或不可执行
- 非 0 退出码
- 超过 3 秒
- 输出不是可解析 JSON
- 每日配额耗尽
- 结果缺少必要字段或链接不是知乎域名

警告日志只包含错误类型、返回码与超时，不包含关键词、stdout、stderr 或正文。

## 5. 前端展示

- 有索引：显示「有人走过类似的路」入口；面板只展示 `@答主`、`《问题标题》`与场景标签。
- 每张卡片唯一出口是「去知乎看看完整经历」，使用 `window.open(answer_url, "_blank")`。
- 空索引：显示 `暂时没有找到完全匹配的经历。[去知乎直接搜索‘{keyword}’]`，点击打开知乎搜索页。
- 关键词为空时使用安全默认值 `关系沟通`。
- 场景标签由前端 `web/lib/anchorTags.ts` 根据 `anchor_keywords` 生成，不读取问题标题或摘要。

## 6. 验证

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_zhihu_cli.py \
  tests/test_cli_quota.py tests/test_anchor_index.py -q
npm --prefix web run test:e2e -- e2e/anchor-tags.spec.ts e2e/anchor-index.spec.ts
```

- 后端覆盖：关键词映射、argv/`shell=False`、超时、非 0 退出、每日配额、字段清洗、隐私日志。
- 前端覆盖：标签映射、唯一出口、空态直搜、Escape 关闭。
- 真实 CLI 可用时，可手动执行一次搜索确认本机路径与鉴权；不要在高频测试中消耗平台额度。

## 7. 上线检查

- [ ] `ZHIHU_CLI_COMMAND` 指向可执行文件，或 `zhihu-cli` 已在 `PATH` 中。
- [ ] CLI 已完成鉴权，能返回 JSON。
- [ ] `ZHIHU_CLI_DAILY_QUOTA` 不超过平台额度。
- [ ] 结果页只出现索引与跳转，不出现回答正文或摘要。
- [ ] 空索引时直搜文案与链接正确。
- [ ] 日志中不出现关键词、stdout、stderr、`Summary` 或 `Content`。

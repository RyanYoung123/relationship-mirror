# 锚点索引：CLI 检索、合规展示与空态

「照见 / Mirror」不再内置静态答主经历，也不保存或展示回答正文。分析完成后，后端从场景标签与事实中提取关键词，通过**官方知乎 CLI**检索，只把可跳转的索引元数据交给前端。

## 1. 数据流

```text
分析完成
  → 从事实中提取具体的主体 + 行为（最多 3 个）
  → 官方 CLI：search zhihu --query <used_keyword> --count 5
  → 清洗：只保留 ContentType == Answer 的 author_name / question_title / answer_url
  → API：anchor_keywords + used_keyword + anchor_indexes
  → 前端：@作者 + 《问题标题》 + 前端生成的场景标签
  → 用户点击「去知乎看看完整经历」跳到原帖
```

- 只使用第一个具体关键词执行一次 CLI；其他关键词只用于前端标签。
- 原始事实与想法不会进入 CLI 参数。
- 没有具体关键词时不调用 CLI，`used_keyword = null`，直接返回空索引。

具体词示例：

| 输入事实 | `used_keyword` |
| --- | --- |
| 男朋友不回消息 | `男朋友 不回消息` |
| 对象因为太忙而没回消息 | `对象 不回消息` |
| 伴侣最近很敷衍 | `伴侣 敷衍` |
| 同事抢了我的项目功劳 | `同事 抢功` |
| 父母总是否定我、贬低我 | `父母 贬低` |

`边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词 MUST NOT 进入检索。

## 2. 索引字段

| 字段 | 说明 |
| --- | --- |
| `author_name` | 答主昵称 |
| `question_title` | 问题标题 |
| `answer_url` | 知乎回答链接，必须是 `http(s)` 且主机为 `zhihu.com` |

`ContentText` 只允许在内存中短暂用于语义重排，不进入 API 响应、日志或存储；`Content`、`Summary`、HTML 正文、发布时间、赞同数、授权状态与咨询信息同样不会暴露。清洗只保留 `ContentType == "Answer"`，最多 5 条，并跳过 Article、缺字段、非知乎链接与重复链接。真实 CLI 的作者字段是 `Data.Items[].AuthorName`。

## 2.1 语义重排：表面匹配 vs 内核匹配

CLI 返回候选后、生成 `anchor_indexes` 前，系统会做一次关系类型 + 冲突性质的双轴判断：

| 维度 | 取值 |
| --- | --- |
| 关系类型 | `romantic`、`family`、`work`、`friend`、`stranger`、`unknown` |
| 冲突性质 | `busy_neglect`、`misunderstanding`、`disinterest`、`control`、`betrayal`、`jealousy`、`boundary`、`avoidance`、`other` |

- **表面匹配**：事件词相同，但关系类型或冲突性质不同，例如“伴侣忙碌不回消息”与“相亲对象厌烦不回消息”。必须丢弃。
- **内核匹配**：关系类型与冲突性质都一致，事件措辞可以不同。才允许保留。
- 任一维度为 `unknown`、判断不确定、重排超时或报错时，丢弃候选并返回空索引。
- 用户仍然可以通过 `used_keyword` 直搜，不会看到错配锚点。

## 3. 配置

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ZHIHU_CLI_COMMAND` | 空，回退 `zhihu-cli` | CLI 可执行文件路径 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | `3` | 单次执行超时 |
| `ZHIHU_CLI_DAILY_QUOTA` | `5000` | 每日调用上限，UTC 跨日重置 |
| `ZHIHU_CLI_LIMIT` | `5` | `--count` 参数，范围 1–10；输出最多 5 条 |
| `MIRROR_ANCHOR_RERANK_ENABLED` | `true` | 是否执行语义重排 |
| `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` | `5` | 单次重排超时 |

鉴权由 CLI 自己管理。应用不读取知乎 Access Secret，也不在 FastAPI 内直接发知乎 HTTP 请求。

## 4. 失败与降级

以下情况都会记录警告并返回空索引，分析主流程仍返回 200：

- CLI 未安装或不可执行
- 非 0 退出码
- 超过 3 秒
- 输出不是可解析 JSON
- 每日配额耗尽
- 结果缺少必要字段、不是 Answer 或链接不是知乎域名
- 语义重排超时、LLM 报错或输出无法解析

警告日志只包含错误类型、返回码与超时，不包含关键词、stdout、stderr、候选标题、`ContentText` 或正文。

## 5. 前端展示

- 有索引：显示「有人走过类似的路」入口；面板只展示 `@答主`、`《问题标题》`与场景标签。
- 每张卡片唯一出口是「去知乎看看完整经历」，使用 `window.open(answer_url, "_blank")`。
- 空索引且 `used_keyword` 非空：显示 `暂时没有找到完全匹配的经历。[去知乎直接搜索‘{used_keyword}’]`，点击打开知乎搜索页。
- 空索引且 `used_keyword = null`：只显示「暂时没有找到完全匹配的经历。」，不提供搜索入口，也不再使用默认词。
- 场景标签由前端 `web/lib/anchorTags.ts` 根据 `anchor_keywords` 生成，不读取问题标题或摘要。

## 6. 验证

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_zhihu_cli.py \
  tests/test_cli_quota.py tests/test_anchor_index.py \
  tests/test_anchor_rerank.py tests/test_prompts.py -q
npm --prefix web run test:e2e -- e2e/anchor-tags.spec.ts e2e/anchor-index.spec.ts
```

- 后端覆盖：具体主体 + 行为映射、抽象词黑名单、argv/`shell=False`、超时、非 0 退出、每日配额、`AuthorName` / Answer-only 清洗、双轴语义重排、重排超时 fail-closed、隐私日志。
- 前端覆盖：标签映射、唯一出口、`used_keyword` 空态、`null` 无入口、Escape 关闭。
- 真实召回用 `tests/test_zhihu_cli_live.py` 显式验证；默认跳过，`ZHIHU_CLI_LIVE=1` 时三个场景各消耗一次 CLI 调用。语义重排测试使用 fake LLM，不调用真实模型。

## 7. 上线检查

- [ ] `ZHIHU_CLI_COMMAND` 指向可执行文件，或 `zhihu-cli` 已在 `PATH` 中。
- [ ] CLI 已完成鉴权，能返回 JSON。
- [ ] `ZHIHU_CLI_DAILY_QUOTA` 不超过平台额度。
- [ ] 结果页只出现索引与跳转，不出现回答正文或摘要。
- [ ] 空索引时 `used_keyword` 非空才显示直搜文案；`null` 时无搜索入口。
- [ ] 日志中不出现关键词、stdout、stderr、`ContentText`、`Summary` 或 `Content`。

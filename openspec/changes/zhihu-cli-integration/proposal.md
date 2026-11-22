# Proposal: 基于官方 CLI 的锚点检索（zhihu-cli-integration）

## Why

上一版 `online-anchor-indexing` 计划由后端直接写 HTTP 调知乎搜索接口。这会重新引入凭证管理、限流、接口兼容和合规风险，也让后端承担了不该承担的抓取职责。官方 Zhihu CLI 已经把鉴权、网络与平台限制封装在工具侧；后端只需执行 CLI、读取索引元数据并跳转原帖。

本变更取代未实现的 `online-anchor-indexing`（该 Change 已删除），并把运行时锚点路径彻底切到 **官方 CLI + 纯索引 + 外跳**。

## What Changes

- **BREAKING**：`OkResponse` 移除 `anchors`，新增 `anchor_keywords: list[str]` 与 `anchor_indexes: list[AnchorIndex]`；`AnchorIndex` 只含 `author_name`、`question_title`、`answer_url`。
- 分析完成后，后端提取 1–3 个关键词，通过 `subprocess` 执行官方 Zhihu CLI（命令为 `<ZHIHU_CLI_COMMAND> search zhihu --query <keyword> --count <数量>`，`ZHIHU_CLI_COMMAND` 是可执行文件路径，默认回退 `zhihu-cli`），MUST NOT 由后端裸写 HTTP 请求知乎。
- 后端 MUST 丢弃 CLI 原始输出中的 `Content`、`Summary` 及任何长文本，只保留索引三字段；不持久化、不把原文写入日志。
- 每日 CLI 调用次数限制在平台额度内（默认 5000，可配置）；3 秒超时；CLI 非 0 退出、未安装、鉴权失败、超时或配额耗尽时，返回空索引并记录警告，不阻塞分析。
- 前端索引面板只展示 `@答主昵称`、`《问题标题》`与前端生成的场景标签；不展示正文或摘要。
- 每张索引卡片唯一出口为「去知乎看看完整经历」，`window.open(answer_url, '_blank')`；不在当前页面嵌入知乎内容。
- 空索引时展示固定兜底：「暂时没有找到完全匹配的经历。[去知乎直接搜索‘{keyword}’]」，点击打开知乎搜索页。
- **退役** `lived-experience-anchors` 与 `zhihu-content-sync`：静态锚点、授权过滤、原文摘录、双出口、离线同步脚本、本地锚点文件与运行时 HTTP 搜索全部退出产品路径。

## Capabilities

### New Capabilities

- `zhihu-cli-anchor-indexing`: 关键词提取、官方 CLI 执行、超时/配额/错误降级、索引字段最小化，以及前端索引面板、标签生成、空态直搜与外跳。

### Modified Capabilities

- `lived-experience-anchors`: 退役全部 6 条旧要求（静态锚点库、授权过滤、场景标签触发、原文面板、双出口、离线同步加载）。
- `zhihu-content-sync`: 退役全部 6 条旧要求（环境变量鉴权、字段清洗、异常兜底、离线边界、关键词搜索、模式协同）；离线 HTTP 脚本不再属于产品。

## Impact

- 后端：`schemas.py`（`AnchorIndex` / `anchor_keywords` / `anchor_indexes`）、`config.py`（CLI 命令、超时、每日配额）、新增 CLI runner、关键词提取器、索引清洗与配额模块、分析 API 接线。
- 前端：`web/lib/types.ts`、`web/components/AnalysisResult.tsx`、新增 `AnchorIndexPanel.tsx` 与 `web/lib/anchorTags.ts`；移除旧 `AnchorDrawer` / `AnchorTrigger` 用法。
- 配置：`.env.example` 增加 `ZHIHU_CLI_COMMAND`、`ZHIHU_CLI_TIMEOUT_SECONDS=3`、`ZHIHU_CLI_DAILY_QUOTA=5000`；标记 `MIRROR_ANCHOR_DATA_PATH`、`ZHIHU_QUESTION_URL`、`ZHIHU_QUESTION_ID` 为 deprecated/移除。
- 数据与脚本：`src/mirror_api/data/anchors.json`、`tests/fixtures/anchors_licensed.json`、`tests/fixtures/zhihu_anchor_library.json`、`scripts/fetch_zhihu_anchors.py` 不再参与产品运行时；脚本标记 deprecated 或删除。
- 测试：旧锚点单元/e2e 大量替换；新增 CLI runner、解析/清洗、超时/非零退出/配额、前端索引面板/标签/空态直搜测试。
- 依赖：后端只使用标准库 `subprocess`；不新增 HTTP 抓取依赖，也不在应用中新增知乎 HTTP 客户端。
- 隐私与合规：只发送确定性关键词给 CLI；原始关系叙述不进入 CLI；不保存/展示正文；日志只记录返回码、超时与计数，不记录 stdout/stderr、关键词或正文。

## Out of Scope

- 不实现知乎 HTTP API、OAuth 或凭证管理；这些交给官方 CLI。
- 不做搜索缓存、离线兜底数据、全文抓取、摘要生成、嵌入 iframe。
- 不做多实例共享配额（MVP 单进程内存计数）。
- 不改变分析流水线三次调用、危机短路、三出口与 Splash/ExitScreen。

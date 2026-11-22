# Tasks

## 1. 响应契约与后端 CLI 检索

- [x] 1.1 修改 `src/mirror_api/schemas.py`：新增 `AnchorIndex(author_name, question_title, answer_url)`；`OkResponse` 移除 `anchors`，新增 `anchor_keywords: list[str]` 与 `anchor_indexes: list[AnchorIndex]`；移除 `AnchorCard` / `AnchorMatch` 的运行时使用。验证：`uv run pytest tests/test_contracts.py -q` 通过。
- [x] 1.2 新增 `src/mirror_api/keyword_extractor.py`：按固定映射从场景标签与事实提取去重、最多 3 个关键词；无命中返回空列表；MUST NOT 使用原始 `thoughts`。验证：`uv run pytest tests/test_keyword_extractor.py -q` 通过，并断言原始输入不进入结果。
- [x] 1.3 新增 `src/mirror_api/zhihu_cli.py`：可执行文件路径读取 `ZHIHU_CLI_COMMAND`（为空回退 `zhihu-cli` 并警告）；子命令固定 `search zhihu`；查询词通过 `--query` 传入；数量通过 `--count` 传入（1–10，默认 5）；支持 `ZHIHU_CLI_TIMEOUT_SECONDS`（默认 3）；使用 argv 列表、`shell=False`、`subprocess.run(timeout=...)`。验证：`uv run pytest tests/test_zhihu_cli.py -q` 通过，断言关键词作为单个 argv 元素且未使用 shell。
- [x] 1.4 新增每日配额模块：默认 5000，`ZHIHU_CLI_DAILY_QUOTA` 覆盖，UTC 跨日重置，线程锁；第 N+1 次不执行 CLI；超时与失败也计数。验证：`uv run pytest tests/test_cli_quota.py -q` 通过，用可注入时钟覆盖跨日重置。
- [x] 1.5 新增 CLI 输出解析与清洗：兼容数组与 `items`/`data`/`results`/`answers`；只保留 `author_name`、`question_title`、`answer_url`；丢弃 `Content`/`Summary`/HTML；跳过缺字段条目；最多 5 条；校验 `http(s)` 且主机为 `zhihu.com`。验证：`uv run pytest tests/test_anchor_index.py -q` 通过，断言输出 JSON 不含 `Summary`/`Content`。
- [x] 1.6 新增 `AnchorIndexService`：关键词 → 配额 → 主关键词执行一次 CLI → 清洗；无关键词或配额耗尽跳过 CLI；所有异常吸收为 `([], keywords)`。验证：`uv run pytest tests/test_anchor_index.py -q -k "service or no_keywords or quota"` 通过。
- [x] 1.7 接入分析 API 与 `create_app`：移除 `AnchorRepository` / `match_anchors` / `to_card` 调用；应用启动不再读取 `MIRROR_ANCHOR_DATA_PATH`；CLI 缺失、非 0、超时、不可解析时记录不含关键词/stdout/stderr 的警告并返回空索引，分析仍为 200。验证：`uv run pytest tests/test_api.py -q` 通过。
- [x] 1.8 新增隐私断言测试：日志中不出现关键词、stdout、stderr、`Summary` 或 `Content`；响应中只含三个索引字段。验证：`uv run pytest tests/test_anchor_index.py -q -k "privacy or log or sanitize"` 通过。

## 2. 前端索引面板、标签与空态

- [x] 2.1 修改 `web/lib/types.ts`：移除 `AnchorCard` / `AnchorMatch`；新增 `AnchorIndex`；`OkResponse` 增加 `anchor_keywords` / `anchor_indexes`。验证：`npm --prefix web run typecheck` 通过。
- [x] 2.2 新增 `web/lib/anchorTags.ts`：按关键词映射「冷暴力 · 沟通中断」等标签，去重、最多 3 个；不读取问题标题或摘要。验证：新增 `web/e2e/anchor-tags.spec.ts` 并运行 `npm --prefix web run test:e2e -- e2e/anchor-tags.spec.ts` 通过。
- [x] 2.3 新建 `web/components/AnchorIndexPanel.tsx`：只展示 `@答主`、`《问题标题》`、前端标签；每卡唯一「去知乎看看完整经历」，`window.open(answer_url, '_blank', 'noopener,noreferrer')`；无正文/摘要/咨询入口；Escape 与遮罩可关闭。验证：`npm --prefix web run typecheck` 通过。
- [x] 2.4 修改 `web/components/AnalysisResult.tsx`：移除旧 `AnchorDrawer` / `AnchorTrigger` 映射；有索引时显示 `anchor-index-trigger` 并打开面板；无索引时显示固定空态 `暂时没有找到完全匹配的经历。[去知乎直接搜索‘{keyword}’]`，无关键词时用 `关系沟通`，点击打开知乎搜索页。验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 通过。
- [x] 2.5 新增 `web/e2e/anchor-index.spec.ts` 并重写/删除 `web/e2e/anchor-drawer.spec.ts`：断言面板只含作者、标题、标签与唯一出口；无 `Summary`/`Content`/原文；点击只调用 `window.open(answer_url, '_blank')`；空索引显示直搜文案且点击打开 `zhihu.com/search`。验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 通过。

## 3. 退役旧路径、文档与全量回归

- [x] 3.1 清理后端旧测试与夹具引用：删除 `tests/test_anchors.py`、`tests/test_anchor_library.py`、`tests/test_fetch_zhihu_anchors.py` 及 `anchors_licensed.json` / `zhihu_anchor_library.json`；移除 `AnchorCard` / `AnchorMatch` 与 `src/mirror_api/anchors.py`；确保没有测试再要求 `MIRROR_ANCHOR_DATA_PATH`。验证：`uv run pytest -q` 通过（314 passed）。
- [x] 3.2 按团队决定**删除**旧离线脚本 `scripts/fetch_zhihu_anchors.py` 与其 `scripts/README.md`，移除仅该脚本使用的 `requests` 依赖；`src/` 不再引用脚本。验证：`uv run ruff check src tests scripts` 通过，`grep` 无 `fetch_zhihu_anchors` 引用。
- [x] 3.3 重写 `.env.example`：移除 `MIRROR_ANCHOR_DATA_PATH`、`ZHIHU_ACCESS_SECRET`、`ZHIHU_QUESTION_ID`、`ZHIHU_QUESTION_URL` 及真实 Secret；增加 `ZHIHU_CLI_COMMAND`、`ZHIHU_CLI_TIMEOUT_SECONDS=3`、`ZHIHU_CLI_DAILY_QUOTA=5000`、`ZHIHU_CLI_LIMIT=5`。验证：配置项与 `src/mirror_api/config.py` 一致。
- [x] 3.4 更新 `README.md`、`docs/anchors.md`、`docs/zhihu-api.md`、`docs/api.md`、`docs/verification.md`：说明 CLI 索引模式、无正文展示、唯一跳转出口、空态直搜、配额/超时降级；删除「本地锚点文件是运行时依赖」「离线同步脚本进入产品路径」的表述。验证：文档命令可执行，文案与实现一致。
- [x] 3.5 全量回归并记录实际输出：`uv run pytest`（314 passed）、`uv run ruff check src tests scripts`（All checks passed）、`uv run mypy src/mirror_api`（23 source files）、`npm --prefix web run typecheck`（通过）、`npm --prefix web run build`（Compiled successfully）、`npm --prefix web run test:e2e`（51 passed）、`openspec validate zhihu-cli-integration --strict`（valid）全部通过；输出已写入 `docs/verification.md`。

## Workflow follow-up

- 实现完成并通过 review 后归档 `zhihu-cli-integration`。
- 归档时确认 `retire_capabilities: true` 已生效：`lived-experience-anchors` 与 `zhihu-content-sync` 主 spec 被移除，不再出现静态锚点、授权过滤、原文摘录、双出口或离线同步要求。
- 归档后确认 `README`、`.env.example` 与主 spec 只描述「官方 CLI 索引 + 跳转 + 空态直搜」，不含本地锚点文件或应用内知乎 HTTP 抓取。

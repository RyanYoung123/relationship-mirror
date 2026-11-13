# Tasks

## 1. 同步脚本：鉴权与请求

- [x] 1.1 新增 `requests` 运行时依赖（`uv add requests`），新建 `scripts/fetch_zhihu_anchors.py`：启动时读取 `ZHIHU_ACCESS_SECRET`（环境变量优先，回退 `.env`），为空则向 stderr 输出「[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。」并以非零状态退出；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py::test_missing_secret_exits_without_network -q` 通过（用 monkeypatch 保证未调用 `requests.get`）。
- [x] 1.2 实现 Bearer 请求：Header 为 `Authorization: Bearer <Secret>`，目标为 `https://developer.zhihu.com/api/v1/content/question_answers`，查询参数固定含 `Limit=5`，并附加 `QuestionId`（优先）或 `QuestionUrl`；目标来自 CLI 或 `ZHIHU_QUESTION_ID` / `ZHIHU_QUESTION_URL`，全部缺失时报错且不发请求；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "bearer or question_id or question_url"` 通过。
- [x] 1.3 增加 `scripts/fetch_zhihu_anchors.py --help` 与模块级 `main()`，保证脚本可独立运行且不导入 FastAPI；验证：`uv run python scripts/fetch_zhihu_anchors.py --help` 退出码为 0，且不发起网络请求。
- [x] 1.4 实现 `zhihu_search(keyword, count=5)`：Bearer `GET https://developer.zhihu.com/api/v1/content/zhihu_search?Query=<keyword>&Count=5`，Header 含 `X-Request-Timestamp`，从 `Items[].Url` 用正则 `question/(\d+)/answer` 提取 Question ID，去重保持首次出现顺序，最多返回 3 个；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "search"` 通过。
- [x] 1.5 实现 `--keyword` 模式：与 `--question-id` / `--question-url` 互斥（后两者可并存并优先 ID）；关键词模式对每个发现的 ID 调用 `question_answers?QuestionUrl=https://www.zhihu.com/question/<id>`（`Limit=5`），按 `post_url` 去重并聚合前 3 条回答，单个 ID 失败继续下一个；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "keyword"` 通过。

## 2. 解析、清洗与原子写入

- [x] 2.1 实现 `Data` 或 `Items` 解析与前 3 条截取；映射 `Author.Name` → `author_name`、`Url` → `post_url`、`Content` → `content`；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "mapping or first_three or data_key"` 通过。
- [x] 2.2 实现内容清洗：用正则去除 HTML 标签，并截取前 300 字；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "strip_html or truncate"` 通过。
- [x] 2.3 成功时原子写入 `data/anchor_library.json`（临时文件 + `os.replace`），固定 `is_consult_open: false`、`consult_url: ""`，且不写入任何 `licensed` 标记；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "atomic or defaults"` 通过，检查目标文件为合法 UTF-8 JSON。

## 3. 异常处理与 Demo 兜底

- [x] 3.1 处理 401/403：打印「API Key 无效或额度耗尽」，退出码 0，且不覆盖/清空已有 `data/anchor_library.json`；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "invalid_key or no_overwrite"` 通过。
- [x] 3.2 处理 429、网络异常/超时、SSL 校验失败与 0 条结果：429 打印额度警告，SSL 提示可用 `--insecure`，其余打印通用警告；全部保留旧文件、退出码 0（SSL 返回非零）；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "rate_limit or network or ssl or empty_result"` 通过。
- [x] 3.3 搜索模式异常兜底：搜索接口 401/403 打印「API Key 无效或额度耗尽」，429 打印额度警告，网络异常或空结果打印通用警告；若 `ZHIHU_QUESTION_ID` 已配置，自动回退直接拉取该 ID，未配置或回退失败时保留旧文件；验证：`uv run pytest tests/test_fetch_zhihu_anchors.py -q -k "search or fallback"` 通过。

## 4. 后端扁平加载与回退

- [x] 4.1 扩展 `AnchorEntry` / `AnchorCard`：新增 `is_consult_open: bool = False` 与 `consult_url: str = ""`，与前端字段对齐；`AnchorRepository.from_file` 自动识别扁平同步格式，按设计映射字段并为缺失项提供默认值（`license_status=pending`、`scene_tags=[]`、`published_at/upvotes/reviewed_at` 安全默认）；`match`/`to_card` 继续只放行 `licensed`，`pending` 只保留在仓库内部供复核；验证：`uv run pytest tests/test_anchor_library.py -q -k "flat or defaults or mapping"` 通过。
- [x] 4.2 实现加载失败回退：`create_app` 在同步文件缺失/损坏/校验失败时回退到内置 `src/mirror_api/data/anchors.json`；内置也失败时记录 Error 日志并使用空仓库，保持应用可启动；验证：`uv run pytest tests/test_anchor_library.py -q -k "fallback or empty"` 通过。
- [x] 4.3 新增 `tests/fixtures/zhihu_anchor_library.json`（3 条虚构数据），覆盖 `is_consult_open`、`consult_url`、`license_status`、`scene_tags` 缺失与存在两种情况；A/B 使用模型支持的 `licensed`（无 `approved` 枚举）、A 的标签使用白名单内的 `冷暴力/已读不回`；验证：夹具可被 `AnchorRepository.from_file` 加载，且 `pending` 条目不参与匹配。

## 5. 前端咨询链接

- [x] 5.1 在 `web/lib/types.ts` 为 `AnchorCard` 增加可选 `is_consult_open` 与 `consult_url`；`AnchorDrawer` 优先读取 `is_consult_open`，缺失时回退 `consultation_open`；未开放或 `consult_url` 为空时显示 disabled「暂未开放咨询」并在下方显示提示；开放且 URL 非空时显示「向 @<author> 提问」并通过 `window.open(consult_url, "_blank")` 打开；「去原帖看看」始终存在并通过 `window.open(source_url, "_blank")` 打开；验证：`npm --prefix web run typecheck` 通过。
- [x] 5.2 更新 `web/e2e/anchor-drawer.spec.ts`：未开放时抽屉内恰好两个按钮（「去原帖看看」+ disabled「暂未开放咨询」）与提示文案、无链接；开放咨询时按钮为「向 @作者 提问」，点击后记录 `window.open` 调用 `consult_url` 与 `source_url`；页面仍无 AI 分身入口；验证：`npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts` 通过。

## 6. 配置、文档与全量回归

- [x] 6.1 在 `.env.example` 增加 `ZHIHU_ACCESS_SECRET=`、可选的 `ZHIHU_QUESTION_URL` 与 `ZHIHU_QUESTION_ID`；把 `data/anchor_library.json` 加入 `.gitignore`（生成文件不提交）；新增 `docs/zhihu-api.md`，记录凭证配置、`--question-url` / `--question-id` / `--insecure` 用法、清洗规则、401/403/429 兜底与人工覆盖步骤；验证：文档中的命令可执行，`git status` 不出现真实生成文件。
- [x] 6.2 更新 `docs/anchors.md` 的人工覆盖流程：必须同时设置 `license_status: "licensed"` 与匹配的 `scene_tags`，否则不会展示或不会命中；验证：按文档修改夹具后，前端可展示咨询链接（由 5.2 覆盖）。
- [x] 6.3 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate zhihu-api-integration --strict` 全部通过；验证：记录每条命令的实际输出。
- [x] 6.4 在 `docs/zhihu-api.md` 增加 `--keyword` 模式说明：搜索端点、`Query`/`Count=5`、`question/(\d+)/answer` 解析、去重与最多 3 个 ID、逐 ID 聚合规则，以及与 `--question-id` / `--question-url` 的互斥关系；验证：文档中的示例命令与实际脚本参数一致。

## Workflow follow-up

- 实现完成并通过 review 后，归档 `zhihu-api-integration`。
- 归档后确认 `lived-experience-anchors` 主 spec 同时保留「仅 licensed 展示」与「consult_url 新标签页」两条要求。

# Proposal: 知乎官方 API 真实数据接入与鉴权（zhihu-api-integration）

## Why

当前锚点库是完全手写的静态演示数据，无法证明「真实他人经历」这条产品价值，也无法演示「向本人提问」的完整闭环。本次变更增加一条**离线**的知乎官方 API 同步链路：开发者在本地用真实 Access Secret 拉取内容、清洗成锚点数据，再交给现有前端展示。

关键边界：知乎 API 只在开发者本地批量同步时调用，FastAPI 运行时仍然只读静态 JSON；自动抓取的数据默认 `pending`，不会绕过「未授权不展示」的既有约束。

## What Changes

- 新增离线同步脚本 `scripts/fetch_zhihu_anchors.py`（使用 `requests`）：
  - 从 `ZHIHU_ACCESS_SECRET` 读取凭证；缺失时立即退出、打印固定错误、**不发起任何网络请求**。
  - 请求头使用 `Authorization: Bearer <Secret>`，目标为 `https://developer.zhihu.com/api/v1/content/question_answers?QuestionUrl=<目标问题链接>`。
  - 解析 `Items` 数组，取前 3 条，映射 `Author.Name` → `author_name`、`Url` → `post_url`、`Content` → `content`；用正则去除 HTML 标签，截取前 300 字。
  - 默认 `is_consult_open: false`、`consult_url: ""`；成功时原子写入 `data/anchor_library.json`。
  - HTTP 429/403 打印固定警告并保留已有文件；网络异常同样回退，不覆盖、不清空。
- 新增 `--keyword` 搜索发现模式：调用 `zhihu_search`（`GET /api/v1/content/zhihu_search?Query=<关键词>&Count=5`）从回答 URL 中解析 Question ID，去重后最多使用 3 个；随后逐个调用 `question_answers`，聚合去重后的前 3 条回答。
- 新增扁平锚点数据的加载能力：`data/anchor_library.json` 可被后端直接读取并转换为现有锚点卡片；缺少授权状态时默认 `pending`，缺少场景标签时默认为空。
- 加载失败时回退到内置 `src/mirror_api/data/anchors.json`；两者都不可用时使用空锚点库，页面不得崩溃。
- 锚点面板的「向本人提问」在答主开放咨询且 `consult_url` 非空时变为高亮链接，使用 `_blank` 打开；否则保持置灰。
- 人工覆盖流程扩展为：在 JSON 中同时设置 `is_consult_open: true`、`consult_url`、`license_status: "licensed"` 与匹配的 `scene_tags`，否则数据不会展示或不会命中视角。

## Capabilities

### New Capabilities

- `zhihu-content-sync`: 离线同步脚本的环境变量鉴权、缺失即失败、Bearer 请求、字段映射与清洗、异常兜底与文件保护。

### Modified Capabilities

- `lived-experience-anchors`: 支持加载离线同步的扁平锚点数据并在损坏时回退；锚点面板的「向本人提问」在开放咨询时成为新标签页链接。

## Impact

- 新增：`scripts/fetch_zhihu_anchors.py`、`data/` 生成目录、`tests/test_fetch_zhihu_anchors.py`、`tests/fixtures/zhihu_anchor_library.json`（虚构测试数据）。
- 后端：`src/mirror_api/anchors.py`（扁平格式加载与回退）、`src/mirror_api/schemas.py`（`consult_url`）、`src/mirror_api/config.py`（可选的同步文件路径）、`src/mirror_api/main.py`（加载失败回退）。
- 前端：`web/lib/types.ts`、`web/components/AnchorDrawer.tsx`、`web/app/globals.css`、`web/e2e/anchor-drawer.spec.ts`。
- 配置与文档：`.env.example` 增加 `ZHIHU_ACCESS_SECRET`；新增 `docs/zhihu-api.md`；更新 `docs/anchors.md` 的人工覆盖与授权步骤；补充 `--keyword` 搜索模式与多 ID 聚合说明。
- 依赖：同步脚本使用 `requests`（新增运行时依赖）；不引入新的 HTTP 库。
- 隐私与授权：自动拉取的数据不提交到仓库，默认 `pending`；只有人工确认授权、场景标签与咨询链接后才可能展示。实时知乎 API **不进入** FastAPI 请求路径。
- 兼容性：现有 `anchors.json` 与 e2e 夹具保持可用；新增字段有默认值，旧数据无需迁移。

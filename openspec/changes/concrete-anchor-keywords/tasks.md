# Tasks

## 1. 检索词契约与具体关键词

- [x] 1.1 在 `src/mirror_api/schemas.py` 为 `OkResponse` 增加 `used_keyword: str | None = None`，并保留 `anchor_keywords` / `anchor_indexes`；新增契约测试断言字段存在、默认 `null`、执行搜索时为字符串。验证：`uv run pytest tests/test_contracts.py -q` 通过。
- [x] 1.2 先写 `tests/test_keyword_extractor.py` 的失败用例：`同事抢了我的项目功劳` → `同事 抢功`（即使场景标签含 `边界不清`）、`父母总是否定我、贬低我` → `父母 贬低`、`男朋友不回消息` → `男朋友 不回消息`；并断言结果不含 `边界` / `沟通` / `职场冲突` / `家庭沟通`。验证：测试先 RED，再进入 1.3。
- [x] 1.3 重写 `src/mirror_api/keyword_extractor.py`：同一事实内匹配主体 + 行为，主体保留原词，无主体时只输出行为；去重、最多 3 个；加入抽象词黑名单，只有抽象标签时返回空列表。验证：`uv run pytest tests/test_keyword_extractor.py -q` 通过。
- [x] 1.4 增加“只有抽象词”的用例并确认系统不执行 CLI：事实只含「我们之间没有边界」时 `anchor_keywords == []`，`used_keyword is None`。验证：对应单元测试通过。
- [x] 1.5 更新 `docs/api.md` 的响应示例与字段说明，写明 `used_keyword` 的 `null` 语义与“只用于空态直搜”的约束。验证：文档中的示例包含 `used_keyword`，且与 `schemas.py` 字段一致。

## 2. CLI 清洗与索引服务

- [x] 2.1 为真实 CLI 响应写失败测试：`{"Code":0,"Data":{"Items":[{"Title":"...","Url":"https://www.zhihu.com/answer/1","AuthorName":"张三","ContentType":"Answer"}]}}` 必须解析出 `author_name == "张三"`。验证：测试先 RED。
- [x] 2.2 修改 `src/mirror_api/anchor_index.py` 的作者字段映射，加入 `AuthorName`，同时保留 `Author.Name` 等旧别名；验证：`uv run pytest tests/test_anchor_index.py -q` 中新增的真实响应用例通过。
- [x] 2.3 增加 `ContentType` 过滤测试：`Data.Items` 同时包含 `Answer` 与 `Article` 时，只保留 Answer；缺少 `ContentType` 的条目跳过。验证：对应测试通过。
- [x] 2.4 修改清洗器只接受 `ContentType == "Answer"`（大小写不敏感），继续丢弃 `ContentText` / `Content` / `Summary` 与 HTML；验证：`uv run pytest tests/test_anchor_index.py -q -k "author or content_type or sanitize"` 通过。
- [x] 2.5 将 `AnchorIndexService.build` 的返回值改为包含 `keywords`、`used_keyword`、`indexes` 的结果对象；无关键词/配额耗尽时 `used_keyword=None`，CLI 调用后为实际 `--query`，CLI 失败时仍保留实际词。验证：`uv run pytest tests/test_anchor_index.py -q -k "used_keyword or service or quota"` 通过。
- [x] 2.6 在 `src/mirror_api/api/analyses.py` 透传 `used_keyword`，并更新 `tests/test_api.py` 断言：正常路径、空关键词、配额耗尽、CLI 失败四种分支的 `used_keyword` 正确。验证：`uv run pytest tests/test_api.py -q` 通过。
- [x] 2.7 更新 `docs/anchors.md` 与 `docs/zhihu-api.md`：说明 `Data.Items[].AuthorName`、`ContentType == "Answer"`、`used_keyword` 与实际 `--query` 的一致性。验证：文档示例与真实响应字段一致。

## 3. 前端空态与标签

- [x] 3.1 修改 `web/lib/types.ts` 的 `OkResponse`，增加 `used_keyword?: string | null`；保留 `anchor_keywords` 供标签使用。验证：`npm --prefix web run typecheck` 通过。
- [x] 3.2 修改 `web/components/AnalysisResult.tsx`：空态只读 `data.used_keyword`；非空显示「暂时没有找到完全匹配的经历。[去知乎直接搜索‘{used_keyword}’]」；`null` 时只显示「暂时没有找到完全匹配的经历。」且不渲染搜索按钮。移除 `primaryKeyword` 对空态的依赖。验证：`npm --prefix web run typecheck` 通过。
- [x] 3.3 更新 `web/lib/anchorTags.ts`：为 `同事 抢功`、`父母 贬低`、`男朋友 不回消息` 增加标签映射；未知具体词回退通用标签；不再用 `primaryKeyword` 产生空态词。验证：`npm --prefix web run test:e2e -- e2e/anchor-tags.spec.ts` 通过。
- [x] 3.4 增加 e2e 场景：`anchor_keywords=["冷暴力"]`、`used_keyword="同事 抢功"`、`anchor_indexes=[]` 时，空态必须显示「同事 抢功」而不是「冷暴力」；`used_keyword=null` 时页面没有搜索按钮且只显示主句。验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts` 通过。
- [x] 3.5 更新 e2e fixture：`okResponse` 增加 `used_keyword`，并保留一个 `anchor_indexes` 为空的变体用于空态测试。验证：`npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts` 通过。

## 4. Live 召回、文档与全量回归

- [x] 4.1 新增 `tests/test_zhihu_cli_live.py`：默认 skip；只有 `ZHIHU_CLI_LIVE=1` 时依次搜索「男朋友 不回消息」「同事 抢功」「父母 贬低」，每个场景断言至少 1 条 `ContentType == "Answer"` 的合法索引，并注明会消耗 3 次 CLI 配额。验证：默认 `uv run pytest -q` 跳过该文件；显式 `$env:ZHIHU_CLI_LIVE="1"; uv run pytest tests/test_zhihu_cli_live.py -q` 通过（需本机 CLI 可用）。
- [x] 4.2 更新 `docs/verification.md`：记录三个场景的单元断言、`AuthorName` / Answer-only 清洗、`used_keyword` 分支、前端空态 e2e，以及 live 测试的开启方式与额度说明。验证：文档命令与实际测试命令一致。
- [x] 4.3 全量回归：`uv run pytest`、`uv run ruff check src tests scripts`、`uv run mypy src/mirror_api`、`npm --prefix web run typecheck`、`npm --prefix web run build`、`npm --prefix web run test:e2e`、`openspec validate concrete-anchor-keywords --strict` 全部通过；把实际输出写入 `docs/verification.md`。验证：逐条记录实际输出。

## Workflow follow-up

- 实现完成并通过 review 后归档 `concrete-anchor-keywords`。
- 归档前确认 `used_keyword`、具体词表、`AuthorName`、Answer-only 与前端空态全部有测试覆盖。
- 归档后确认主 spec 仍只描述“CLI 索引 + 跳转 + 空态直搜”，不重新引入抽象词或 Article。

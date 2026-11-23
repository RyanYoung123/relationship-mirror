# Proposal

## Why

当前锚点链路有两个真实可用性问题：

1. **假性空态**：真实 CLI 返回 `Data.Items[].AuthorName`，但清洗器只识别 `author_name` / `Author.Name`，导致所有真实结果因作者为空被丢弃。用户看到空态，但同词去知乎搜索却有大量内容。
2. **关键词过度抽象**：提取器优先使用 `边界`、`职场冲突`、`家庭沟通` 等标签，`边界` 规则又排在 `职场冲突` 前，导致「同事抢功」被搜成「边界」，「父母贬低」被搜成「家庭沟通」。同时没有 `used_keyword` 字段，前后端检索词缺少显式契约。

本次变更把检索词改为具体的行为/场景词，固定 `used_keyword` 契约，并修正真实 CLI 输出映射与 Answer-only 过滤。

## What Changes

- **关键词具体化**：用“主体 + 行为”词表替换抽象规则；禁止 `边界`、`沟通`、`内耗`、`职场冲突`、`家庭沟通` 等抽象词。示例：
  - 男朋友不回消息 → `男朋友 不回消息`
  - 同事抢功 → `同事 抢功`
  - 父母贬低 → `父母 贬低`
- **检索词契约**：`OkResponse` 新增 `used_keyword: str | None`。只有真正执行 CLI 时才写值，且 MUST 等于传给 `--query` 的字符串；无具体关键词、配额耗尽等未执行 CLI 的情况为 `null`。
- **空态语义**：前端兜底只使用 `used_keyword`，不再使用 `anchor_keywords[0]` 或默认词。`used_keyword` 非空时显示直搜文案；为 `null` 时只显示「暂时没有找到完全匹配的经历。」，不提供通用搜索入口。
- **真实 CLI 输出映射**：清洗器支持 `Data.Items[].AuthorName`，只保留 `ContentType == "Answer"` 的结果，丢弃 Article、`ContentText` 与任何长文本。
- **验证**：新增三个核心场景的单元测试、真实 CLI 响应形态测试、前端 `used_keyword` 一致性 e2e，以及显式开启的 live 召回测试（默认跳过，避免消耗额度）。
- 文档同步更新 API 契约、锚点说明与验证记录。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `zhihu-cli-anchor-indexing`: 检索词具体化、`used_keyword` 契约、真实 CLI `AuthorName` 映射、Answer-only 索引与空态直搜语义。

## Impact

- 后端：`schemas.py`（`used_keyword`）、`keyword_extractor.py`（具体词表与抽象词黑名单）、`anchor_index.py`（`AuthorName` / `ContentType` / `used_keyword`）、`api/analyses.py`（透传）。
- 前端：`web/lib/types.ts`、`web/components/AnalysisResult.tsx`、`web/lib/anchorTags.ts`、e2e fixtures。
- 测试：`tests/test_keyword_extractor.py`、`tests/test_anchor_index.py`、`tests/test_api.py`、`web/e2e/anchor-index.spec.ts`；新增可选的 live CLI 测试。
- 文档：`docs/api.md`、`docs/anchors.md`、`docs/zhihu-api.md`、`docs/verification.md`。
- 依赖：无新增依赖。
- 额度：live 测试默认跳过；显式开启后会为三个场景各消耗一次 CLI 调用。

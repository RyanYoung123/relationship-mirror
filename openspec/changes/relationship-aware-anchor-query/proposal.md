# Proposal

## Why

当前输入经常只写“他/她/对方”，系统无法知道这是“男朋友”还是“同事”。关键词提取只能得到 `不回消息`，CLI 召回大量泛化内容，兜底直搜也只能搜 `不回消息`，与用户真实关系不符。

这不是单纯的提取器问题：关系信息根本没有进入请求。需要把关系上下文变成显式输入，并让锚点查询、语义重排和兜底直搜共用同一个关系主体。

## What Changes

- **BREAKING**：`AnalyzeResponse` 增加 `needs_relationship` 状态；`OkResponse` 增加 `anchor_status`。
- 输入页增加提示：写清关系、时间、行为与对方反应，会更容易匹配。
- 分析前检测关系：facts/thoughts 中显式出现「男朋友/同事/父母」等时直接分析；只有代词时返回 `needs_relationship`，前端内联选择关系，不进入三次 LLM 调用。
- 关系选项：男朋友、女朋友、伴侣、配偶、父母、子女、同事、领导、朋友、其他、不确定。
- 「其他」允许自由输入具体关系，先做确定性大类映射；未命中时提供可选关系大类。未映射且未选大类按 `unknown` 处理。
- `unknown` 时分析照常进行，但跳过 CLI 锚点搜索：`used_keyword=null`、`anchor_keywords=[]`、`anchor_indexes=[]`、`anchor_status="needs_relationship"`；结果页只显示「补充关系后再匹配」，不提供直搜入口。
- 新增 `POST /api/anchors/rematch`：结果页补充关系后只重跑关键词提取、CLI 与 rerank，不重跑三次 LLM。最多 2 次/分析，`unknown` 不计次且不调用 CLI。
- 关键词提取接受关系主体：即使事实只写「他一直没有回复」，选择「男朋友」后输出 `男朋友 不回消息`。
- 语义重排使用显式关系大类；「其他」先映射再重排，不再让模型从「他」猜关系。
- 前端新增关系选择器、结果页「补充关系后再匹配」状态与 rematch 交互。
- 测试覆盖关系检测、`needs_relationship`、未知关系跳过 CLI、`其他`映射、rematch 限额、关键词主体注入与空态。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `intake-validation`: 新增分析前关系澄清、`needs_relationship` 状态、关系选项与「其他」自由文本校验。
- `analysis-pipeline`: 请求增加关系上下文；缺少关系时在三次 LLM 调用前返回 `needs_relationship`；`unknown` 允许分析但跳过锚点。
- `zhihu-cli-anchor-indexing`: 关系主体注入关键词、`anchor_status`、未知关系空态、rematch 接口与显式关系重排。

## Impact

- 后端：`schemas.py`、`intake.py`、`api/intake.py`、`api/analyses.py`、新增关系检测/rematch 路由、`anchor_index.py`、`keyword_extractor.py`、`anchor_rerank.py`、`main.py`。
- 前端：`web/lib/types.ts`、`IntakeForm.tsx`、`AnalysisResult.tsx`、新增关系选择器与 rematch 状态、e2e fixtures。
- API：新增 `needs_relationship` 响应状态、`POST /api/anchors/rematch`、`anchor_status` 字段。
- 测试：`test_intake.py`、`test_api.py`、`test_keyword_extractor.py`、`test_anchor_index.py`、`test_anchor_rerank.py`、新增 rematch/relationship 测试、前端 e2e。
- 文档：API、锚点、验证记录、README。
- 依赖：无新增依赖。
- 配额：`unknown` 不调用 CLI；rematch 最多 2 次/分析，仍受每日 CLI 配额限制。

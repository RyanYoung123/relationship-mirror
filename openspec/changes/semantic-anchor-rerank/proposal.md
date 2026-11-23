# Proposal

## Why

当前锚点检索只保证“事件词”相同，无法区分关系内核。用户是“伴侣因为忙没回消息”，CLI 可能召回“相亲对象因为厌烦不回消息”；两者表面都是“不回消息”，但关系类型与冲突性质完全不同，展示出来会误导用户。

同时，当前提取器虽然支持“主体 + 行为”，但行为词表缺少“没回消息 / 没回复 / 未回复”等口语表达。事实未命中时回退到场景标签，最终只剩 `不回消息`，进一步放大表面匹配问题。

## What Changes

- **补全具体行为词**：加入 `没回消息`、`没回复`、`未回复`、`没理我`、`微信不回`、`电话不接`、`敷衍`、`不主动`、`回避` 等；保持主体优先，例如 `对象因为太忙而没回消息` → `对象 不回消息`。
- **保留候选的语义材料**：在清洗前保留 `Answer` 候选的 `Title` / `ContentText`，仅供内部重排使用；不进入 API、日志或存储。
- **新增语义重排**：在 CLI 返回后、生成 `anchor_indexes` 前，执行一次批量 LLM 判断，同时识别关系类型与冲突性质；只有两者都匹配的候选才保留。
- **精确优先**：关系或冲突为 `unknown`、判断不确定、重排超时或报错时，一律丢弃候选并返回空索引；前端沿用现有 `used_keyword` 兜底。
- **隐私边界**：`Title` / `ContentText` 只用于本次重排，MUST NOT 返回前端、写日志、写入错误信息或持久化。
- **配置与可观测性**：增加重排开关与超时配置；日志只记录耗时、候选数、保留数与错误类型。
- **测试**：覆盖口语行为词、表面错配丢弃、内核匹配保留、全部丢弃、超时降级、隐私不泄露；真实 LLM 不进入默认测试。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `zhihu-cli-anchor-indexing`: 补全具体行为词；允许 `ContentText` 仅用于内部语义重排；新增关系/冲突双轴语义重排与失败降级；新增重排隐私边界。

## Impact

- 后端：`keyword_extractor.py`、`anchor_index.py`、`llm.py`、`prompts.py`、新增 `anchor_rerank.py` 与 `prompts/anchor_rerank.md`、`config.py`、`main.py`。
- API：`OkResponse` 结构不变；`anchor_indexes` 可能因重排更少或为空；`used_keyword` 语义不变。
- 前端：无需改契约；继续使用现有 `used_keyword` 空态。
- 测试：新增 `tests/test_anchor_rerank.py`，扩展 `test_keyword_extractor.py`、`test_anchor_index.py`、`test_api.py`。
- 配置：`MIRROR_ANCHOR_RERANK_ENABLED`、`MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS`。
- 外部依赖：复用现有 OpenAI 兼容 LLM 客户端，不新增库。
- 性能：每次分析最多增加一次批量 LLM 调用；默认 2 秒超时，失败返回空索引。
- 隐私：候选标题与摘要会发送给配置的模型供应商，仅用于重排；不持久化、不记录、不返回前端。

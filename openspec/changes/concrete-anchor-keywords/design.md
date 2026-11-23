# Design

## Context

参见 `proposal.md`。当前实现有两个已证实的问题：

- `src/mirror_api/anchor_index.py` 的作者字段只接受 `author_name` / `Author.Name` / `author.name` / `author`，而真实 CLI 返回 `Data.Items[].AuthorName`，导致所有真实结果被当作“缺少作者”丢弃。
- `src/mirror_api/keyword_extractor.py` 按固定规则顺序从场景标签与事实中取词，`边界` 规则排在 `职场冲突` 前，且 `interpretation.md` 的场景标签白名单本身偏抽象，导致「同事抢功」可能变成「边界」。

`OkResponse` 目前只有 `anchor_keywords` 与 `anchor_indexes`，没有“实际执行搜索的词”这一契约。

## Goals / Non-Goals

**Goals:**

- 提取具体的主体 + 行为检索词，禁止抽象词进入 CLI。
- 增加 `used_keyword: str | None`，保证它等于实际 `--query`；未执行 CLI 时为 `null`。
- 修正真实 CLI 输出映射：`Data.Items[].AuthorName`，只保留 `ContentType == "Answer"`。
- 前端空态只读 `used_keyword`：非空显示直搜文案，`null` 只显示主句且不提供搜索入口。
- 用三个核心场景覆盖单元、契约、e2e 与可选 live 召回验收。

**Non-Goals:**

- 不新增第四次 LLM 调用，不让模型直接生成搜索词。
- 不改变分析流水线的事实/视角/行动结构，不改变 CLI 的 argv 安全约束。
- 不做多关键词并行搜索；每次分析仍只执行一次 CLI。
- 不把 Article 纳入索引；文章不满足“答主 + 问题标题 + 回答链接”的语义。
- 不做搜索结果缓存或离线兜底。

## Decisions

### 1. 确定性“主体 + 行为”词表，而不是 LLM 提取

继续使用确定性提取，避免新增调用、延迟与不可测的模型输出。词表分两层：

```text
SUBJECTS（保留原词）：
  同事、领导、老板、父母、妈妈、爸爸、家人、
  伴侣、男朋友、女朋友、老公、老婆、朋友

BEHAVIORS（归一化到具体行为）：
  抢功、冒领、贬低、否定、打击、羞辱、控制、干涉、
  不回消息、已读不回、冷暴力、冷战、沉默、忽视、
  排挤、孤立、猜疑、查手机、出轨、撒谎、比较、打断
```

匹配规则：

1. 在同一条 `Fact.fact` 文本中查找行为词；找到后，再在同一句查找主体词。
2. 有主体：输出 `<主体> <行为>`；无主体：只输出 `<行为>`。
3. 主体保留用户原词；不做 `男朋友 -> 伴侣` 的归一化。
4. 场景标签只作为补充来源，且只接受具体标签（`冷暴力`、`已读不回`、`长期忽视`）。
5. 去重、保持首次出现顺序、最多 3 个；第一个作为 `used_keyword`。

示例：

| 事实 | 输出 |
| --- | --- |
| 同事抢了我的项目功劳 | `同事 抢功` |
| 父母总是否定我、贬低我 | `父母 贬低` |
| 男朋友不回消息 | `男朋友 不回消息` |
| 领导在会上否定我 | `领导 否定` |
| 同事排挤我 | `同事 排挤` |
| 对方冷暴力 | `冷暴力` |

考虑过的替代方案：

- **LLM 直接输出搜索词**：召回可能更灵活，但增加调用成本、延迟、幻觉与测试不稳定性；且当前问题可以用确定性规则解决。
- **直接发送原始事实**：召回最高，但会把完整关系叙述交给外部 CLI，违反当前“只发送派生关键词”的隐私边界。
- **保留独立行为特例**：曾考虑 `不回消息` 不加主体，但用户明确选择保留主体，统一规则更可预测。

### 2. 抽象词黑名单

最终 `used_keyword` 与 `anchor_keywords` 都禁止出现：

```text
边界、沟通、内耗、情绪、关系、自我、成长、
安全感、信任、亲密关系、冲突、压力、焦虑、
依赖、回避、讨好、职场冲突、家庭沟通
```

黑名单是提取器的最后一道过滤：即使某条规则命中，也不能返回黑名单词。若过滤后为空，则不执行 CLI，`used_keyword=null`。

`interpretation.md` 的场景标签白名单不直接作为搜索词；它仍服务视角分类与前端标签。搜索词从 `facts` 的具体行为中提取，避免把推演标签当成用户事实。

### 3. `used_keyword` 契约

`OkResponse` 增加：

```python
used_keyword: str | None = None
```

语义：

| 分支 | `anchor_keywords` | `used_keyword` | `anchor_indexes` |
| --- | --- | --- | --- |
| 无具体关键词 | `[]` | `null` | `[]` |
| 有词但配额耗尽，未调用 CLI | 原始词列表 | `null` | `[]` |
| CLI 已调用，结果为空 | 原始词列表 | 实际 `--query` | `[]` |
| CLI 已调用，有结果 | 原始词列表 | 实际 `--query` | 索引 |
| CLI 报错/超时 | 原始词列表 | 实际 `--query` | `[]` |

`used_keyword` 只表示“真正发出去的词”，不是“建议词”。配额耗尽或没有关键词时保持 `null`，前端不伪造搜索入口。

服务层返回结构从 tuple 改为显式结果对象，避免三个值的顺序错误：

```python
@dataclass(frozen=True)
class AnchorIndexResult:
    keywords: list[str]
    used_keyword: str | None
    indexes: list[AnchorIndex]
```

`anchor_keywords` 保留，用于前端标签与调试；`used_keyword` 是唯一可用于空态直搜的词。

### 4. 真实 CLI 输出映射与 Answer-only

真实搜索响应形态：

```json
{
  "Code": 0,
  "Data": {
    "Items": [
      {
        "Title": "...",
        "ContentText": "...",
        "Url": "https://www.zhihu.com/answer/123",
        "AuthorName": "张三",
        "ContentType": "Answer"
      }
    ]
  }
}
```

清洗规则：

- 顶层兼容 `Data.Items`、`items`、`results`、`answers` 等常见包装。
- 作者字段兼容 `AuthorName`、`Author.Name`、`author_name`、`author.name`、`author`。
- 标题取 `Title` 或 `question_title`；链接取 `Url` 或 `answer_url`。
- 只保留 `ContentType == "Answer"`（大小写不敏感）；缺少 `ContentType` 的条目按非 Answer 跳过。
- 丢弃 `ContentText`、`Content`、`Summary` 与任何 HTML 正文。
- 仍要求 `http(s)` 且主机为 `zhihu.com`；链接可带 UTM 参数。
- 最多 5 条，按链接去重。

考虑过的替代方案：

- **保留 Article**：召回更高，但 `Title` 不是问题标题，“答主”语义也不准确；用户已选择只保留 Answer。
- **按 ContentType 缺失时默认保留**：会把未知内容混入；严格跳过更安全。

### 5. 前端空态与标签

`web/lib/types.ts`：

```ts
used_keyword?: string | null;
```

`AnalysisResult`：

```text
usedKeyword = data.used_keyword?.trim() ?? ""
if indexes.length > 0: 显示入口与面板
else if usedKeyword: 显示固定直搜文案 + 打开知乎搜索
else: 只显示「暂时没有找到完全匹配的经历。」
```

不再使用 `primaryKeyword(anchor_keywords)` 作为空态词。`anchorTags.ts` 中：

- `sceneTagsForKeywords` 继续基于 `anchor_keywords` 生成标签。
- 增加具体词映射，例如 `同事 抢功`、`父母 贬低`、`男朋友 不回消息`；未知词仍回退到通用标签。
- `primaryKeyword` 与 `DEFAULT_FALLBACK_KEYWORD` 可以移除，或仅保留给旧数据迁移；新空态不依赖它们。

旧 `sessionStorage` 结果可能没有 `used_keyword`；此时按 `null` 处理，只显示主句，不猜测关键词。

### 6. 测试与 live 召回

单元测试不调用真实 CLI：

- 三个核心场景的提取断言。
- 真实 `Data.Items[].AuthorName` 清洗断言。
- `ContentType` 过滤断言。
- `used_keyword` 的三个分支：执行、无词、配额耗尽；CLI 失败仍保留实际词。
- 前端 e2e 故意让 `anchor_keywords` 与 `used_keyword` 不同，证明空态只读 `used_keyword`；`null` 时无链接。

真实召回测试：

- 文件：`tests/test_zhihu_cli_live.py`。
- 只有 `ZHIHU_CLI_LIVE=1` 才执行；默认 `pytest.mark.skipif`。
- 三个查询各调用一次 `zhihu-cli search zhihu --count 5`，经清洗后断言至少 1 条 Answer。
- 失败信息包含场景名与关键词，不输出完整 stdout。
- 该测试计入 `ZHIHU_CLI_DAILY_QUOTA`，默认 CI 不运行。

考虑过的替代方案：

- **把 live 测试放进默认 pytest**：会消耗额度、依赖网络与 CLI 安装，导致 CI 不稳定；不采用。
- **只做手工验证**：无法防回归；采用默认跳过、显式开启的自动化测试更稳。

### 7. 兼容与迁移

- `used_keyword` 是新增字段，旧客户端可忽略；Pydantic 默认 `None`。
- `anchor_keywords` 保留，避免前端标签与现有字段断裂。
- 先部署后端字段与清洗修复，再部署前端空态；旧前端在正常路径仍使用 `anchor_keywords[0]`，但至少不会崩溃。
- 回滚：移除 `used_keyword` 读取、恢复旧提取器与旧清洗字段；无数据迁移。

## Risks / Trade-offs

- [主体 + 行为查询可能过窄] → 三个 live 场景验证；若召回不足，调整词表或行为归一化，不改变 `used_keyword` 契约。
- [Answer-only 可能降低召回] → live 测试必须覆盖三个场景；若某场景只有 Article，需要回到设计层讨论是否扩大内容类型，而不是静默放宽。
- [主体词可能暴露关系细节] → 只发送 `男朋友`、`同事`、`父母` 这类通用主体，不发送原始事实、姓名或具体地点。
- [抽象词黑名单维护成本] → 先覆盖明确抽象词；新增词表时同步测试，不依赖模型。
- [live 测试消耗额度] → 默认跳过，显式 `ZHIHU_CLI_LIVE=1`，文档标注每次三调用的成本。
- [真实 CLI 字段可能继续变化] → 同时兼容 `AuthorName` 与嵌套 `Author.Name`，并保留真实响应夹具测试。

## Migration Plan

1. 先写失败测试：三个场景、`AuthorName`、`ContentType`、`used_keyword`、前端空态。
2. 修改 `schemas.py` 与服务返回结构，接入 `used_keyword`。
3. 重写 `keyword_extractor.py` 的主体/行为词表与黑名单。
4. 修改 `anchor_index.py` 的真实字段映射与 Answer-only 过滤。
5. 修改前端类型、空态与标签映射。
6. 增加 opt-in live 测试与文档，跑全量回归。
7. 回滚时按第 2–5 步反向恢复；无数据库或持久化迁移。

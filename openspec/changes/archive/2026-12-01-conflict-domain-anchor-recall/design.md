# Design

## Context

参见 `proposal.md`。当前锚点链路是：

```text
facts / perspectives
  -> extract_keywords（词表 + 领域规则）
  -> 有词才调用 CLI
  -> parse_candidates
  -> LLM rerank（关系 + 冲突性质）
  -> sanitize 后返回前端
```

已有能力包括关系主体归一化、债务/职场功劳的确定性规则、`used_keyword` 契约、rerank 失败 fail-closed，以及 `anchor_topic` 六值映射。真正的问题是**覆盖**：

- 用户换一种说法时，`extract_keywords` 返回空列表，CLI 根本不会执行。
- rerank 只能看到模型自己推断的冲突性质，无法接收一个明确的冲突域。
- 空态话题只按关系类型推荐，无法区分「朋友借钱不还」与「同事抢功」。
- 默认测试验证的是链路分支，无法说明真实 CLI 的召回情况。

因此本变更不重写检索链路，只在「确定性失败」的位置增加一次受限的结构化兜底，并让冲突域沿查询、重排、话题三段显式传递。

## Goals / Non-Goals

**Goals:**

- 确定性关键词为空时，用一次结构化调用补上冲突域，而不是无限扩写词表。
- 冲突域到查询词必须经过固定模板，模型不能生成自由搜索词、URL 或标签。
- `used_keyword` 继续等于实际传给 CLI 的 `--query`。
- rerank 能接收显式冲突域，并保留原有 fail-closed 行为。
- 话题推荐能区分债务与职场功劳。
- 真实 CLI 召回验收覆盖债务场景，并输出可定位的记录。

**Non-Goals:**

- 不把每次分析都改成 LLM 冲突判断。
- 不新增 `suggested_keyword`，不展示未实际搜索的词。
- 不改 CLI argv、超时、配额、候选清洗与候选数量上限。
- 不改 rematch 的 2 次限制。
- 不新增数据库、账号、跨会话存储或历史记录。
- 不让默认 CI 执行真实 CLI。
- 不在前端新增自由输入或额外出口。

## Decisions

### 1. 新增 `conflict_domain` 模块，承载枚举、解析器与查询模板

新增 `src/mirror_api/conflict_domain.py`：

```python
ConflictDomain = Literal[
    "debt",            # 借钱/欠款不还
    "work_credit",     # 职场功劳被冒领
    "no_reply",        # 回应缺失
    "belittle",        # 贬低、否定
    "control",         # 控制、干涉
    "boundary",        # 越界、排挤
    "jealousy",        # 猜疑、查手机
    "betrayal",        # 背叛、出轨
    "avoidance",       # 冷战、回避
    "misunderstanding",# 误会
    "other",           # 无法归类
]

@dataclass(frozen=True, slots=True)
class ConflictResolution:
    domain: ConflictDomain
    evidence: str
    confidence: float

class ConflictDomainResolver(Protocol):
    def resolve(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
    ) -> ConflictResolution | None: ...
```

`LLMConflictDomainResolver` 只读取已清洗的 `facts` 与 `perspectives`，不接收原始 `thoughts`。它：

- 使用固定 prompt（`prompts/conflict_domain.md`）与严格 JSON schema。
- 校验 `domain` 属于枚举。
- 校验 `evidence` 是 facts 拼接文本或 perspectives 文本的子串。
- 校验 `confidence >= min_confidence`（默认 `0.7`）。
- 任一校验失败、超时、非法 JSON 或 `other` 都返回 `None`。

证据校验在解析器内部完成，因为它同时持有来源文本；调用方只收到可信结果。日志只记录 `error_type`，不记录事实、证据或模型输出。

### 2. 查询模板是闭集，主体来自关系上下文

`QUERY_BEHAVIOR` 只包含固定行为词：

| 冲突域 | 查询行为 |
| --- | --- |
| `debt` | `借钱不还` |
| `work_credit` | `抢功` |
| `no_reply` | `不回消息` |
| `belittle` | `贬低` |
| `control` | `控制` |
| `boundary` | `排挤` |
| `jealousy` | `猜疑` |
| `betrayal` | `出轨` |
| `avoidance` | `冷战` |
| `misunderstanding` | `误会` |
| `other` | 不生成 |

```python
def query_for_conflict(
    domain: ConflictDomain,
    subject: str | None,
) -> str | None:
    behavior = QUERY_BEHAVIOR.get(domain)
    if behavior is None:
        return None
    normalized = normalize_subject(subject)
    return f"{normalized} {behavior}" if normalized else behavior
```

`normalize_subject` 复用现有别名规则：`好朋友`→`朋友`、`好友`→`朋友`、`老员工`→`同事`。没有主体时只返回行为词，不猜测主体。

考虑过的替代方案：

- **让 LLM 直接输出查询词**：召回可能更高，但会破坏 `used_keyword` 的实际查询契约，也无法在测试中稳定断言，且抽象词容易重新混入。
- **继续扩展 `_BEHAVIORS` 词表**：对已知样例有效，但每次新增叙述方式都要改代码，无法覆盖长尾。
- **每次分析都调用冲突域模型**：多一次模型成本与延迟，而大多数常见输入已有确定性关键词。

### 3. 兜底顺序：确定性优先，只在空结果时调用一次

`AnchorIndexService.build` 调整为：

```text
relationship 缺失/unknown -> needs_relationship
extract_keywords(...)
  ├─ 有词 -> 使用首个词；冲突域由关键词推断
  └─ 无词 -> 调用一次 domain_resolver
        ├─ 接受且可生成模板 -> 模板词作为 keywords[0]
        └─ 拒绝/other/失败 -> no_match，不调用 CLI
quota -> CLI -> parse -> rerank(conflict=...)
```

关键词到冲突域的确定性推断：

```python
def conflict_from_keywords(keywords: Sequence[str]) -> ConflictDomain | None:
    if any(keyword.endswith("借钱不还") for keyword in keywords):
        return "debt"
    if any(keyword.endswith("抢功") for keyword in keywords):
        return "work_credit"
    return None
```

只识别这两个已有确定性规则能保证高置信度的领域。其他冲突域交给 rerank 自己判断，避免凭空猜测。

`AnchorIndexResult` 增量增加内部字段：

```python
conflict: ConflictDomain | None = None
```

它不进入公开 API，只用于 rerank 与话题映射。

### 4. rerank 接收显式冲突域，不改变 fail-closed

`AnchorReranker` 协议与 `LLMAnchorReranker.rerank` 增加可选 `conflict` 参数：

```python
def rerank(
    ...,
    conflict: ConflictDomain | None = None,
) -> list[AnchorCandidate]: ...
```

`build_anchor_rerank_request` 在 payload 中增加 `user_conflict`。prompt 规则：

- `user_conflict` 非空时，`user.conflict` MUST 直接使用该值。
- `user_conflict` 为空时，保持现有行为，由模型判断。
- 候选的冲突枚举增量允许 `debt` 与 `work_credit`。
- 只有候选 `relationship` 与 `conflict` 都等于用户值时才 `keep=true`。
- 超时、非法 JSON、未知枚举仍返回空列表，由前端走既有空态。

`anchor_rerank.py` 的 `Conflict` 字面量增加两个值；比较逻辑不变。

### 5. 话题映射按冲突域优先

`relationship.py` 的 `AnchorTopic` 增加 `friend_debt` 与 `work_credit`，并新增：

```python
_TOPIC_BY_CONFLICT: dict[str, AnchorTopic] = {
    "debt": "friend_debt",
    "work_credit": "work_credit",
}

def topic_for_relationship(
    context: RelationshipContext | None,
    conflict: str | None = None,
) -> AnchorTopic | None:
    ...
```

顺序：

1. `context` 为 `None` 或 `unknown` → `None`。
2. `conflict` 命中专用映射 → 专用话题。
3. 否则沿用现有关系映射。

API 层只在 `status not in {"error", "needs_relationship"}` 时传 `anchor_result.conflict`。

前端 `anchorTags.ts` 增加：

| `anchor_topic` | 标签 | 搜索 query |
| --- | --- | --- |
| `friend_debt` | 朋友关系与金钱 | `朋友关系 金钱` |
| `work_credit` | 职场功劳与沟通 | `职场功劳 沟通` |

旧缓存缺少字段仍回退 `general`。

### 6. 真实召回验收输出结构化记录

`tests/test_zhihu_cli_live.py` 的场景扩展为：

```python
SCENARIOS = (
    ("伴侣不回消息", "男朋友 不回消息", "no_reply"),
    ("同事抢功", "同事 抢功", "work_credit"),
    ("父母贬低", "父母 贬低", "belittle"),
    ("朋友借钱不还", "朋友 借钱不还", "debt"),
)
```

每个场景：

- 调用真实 CLI。
- 记录 `scenario`、`conflict_domain`、`query`、`candidate_count`、`status`（`matched` / `no_match`）。
- 断言至少一条合法 Answer。
- 记录不包含 `thoughts`、候选正文或证据全文。

记录使用 `print(..., flush=True)`，在 `pytest -s` 下可定位；默认 CI 仍然整文件跳过。

### 7. 配置与装配

`Settings` 增加：

```python
anchor_conflict_llm_enabled: bool = True
anchor_conflict_llm_timeout_seconds: float = 2.0
anchor_conflict_llm_min_confidence: float = Field(default=0.7, ge=0, le=1)
```

`create_app` 构造 `LLMConflictDomainResolver` 并注入 `AnchorIndexService`。测试可以通过 `anchor_index_service` 注入 fake，不影响现有 API 测试。

## Risks / Trade-offs

| 风险 | 缓解 |
| --- | --- |
| 兜底模型把长尾叙述误判成错误领域 | 固定枚举 + 证据必须可定位 + 置信度阈值 + `other` 不检索 |
| 新增一次 LLM 调用拖慢响应 | 只在确定性关键词为空时调用，默认超时 2s，失败静默回退 |
| 查询模板覆盖不足 | 模板是闭集，新增领域需要显式加映射与 spec；不会让模型自由生成 |
| rerank 显式冲突域过严 | 只在确定性规则或合法 resolver 结果时传入；否则保持模型判断 |
| `anchor_topic` 前端不识别新值 | 前端与后端同时增量扩展，旧缓存回退 `general`，e2e 覆盖 |
| live 测试消耗配额 | 仍由 `ZHIHU_CLI_LIVE=1` 显式开启，默认跳过 |

## Migration Plan

1. 先加后端单元测试与前端契约测试，确认 RED。
2. 新增 `conflict_domain.py`、prompt 与 resolver 测试。
3. 接入 `AnchorIndexService`，保持既有测试不变。
4. 扩展 rerank、话题映射与 API。
5. 前端增加两个话题标签与 URL，扩展 e2e。
6. 更新 live 测试与文档。
7. 全量回归后归档，不保留兼容分支。

没有数据迁移；`anchor_topic` 是响应字段，旧缓存缺失时已回退 `general`。

## Open Questions

- `boundary` 的查询行为选「排挤」是否会漏掉「越界」类内容，需要在真实召回验收中观察。
- `misunderstanding` 的「误会」是否足够具体，若召回质量差，后续可改为更具体的行为词。
- 是否为 resolver 增加缓存以避免同一分析 rematch 时重复调用；本变更先不做，rematch 仍受 2 次限制。

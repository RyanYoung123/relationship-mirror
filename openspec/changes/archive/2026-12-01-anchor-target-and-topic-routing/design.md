# Design

## Context

参见 `proposal.md`。当前关系预检是确定性规则：`我 + 关系词`、`他/她是 + 关系词`、句首/标点后的裸提及。它有两个直接后果：

- 「我借给好朋友」不命中，因为「好朋友」不在词表，且「借给」不是现有边界。
- 「同组的老员工……领导」会把后文旁观的「领导」当成关系主体。

关键词提取同样只覆盖有限行为词，债务与职场功劳样例都返回空列表，导致 `used_keyword=null`、不调用 CLI、进入 `no_match`。前端空态话题又是固定常量「亲密关系与沟通」。

## Goals / Non-Goals

**Goals:**

- 明确关系在同一句话或同一动作里出现时，不再追问。
- 区分「冲突对象」与「旁观者」，避免把领导、第三方朋友当成目标。
- 只在低置信度输入上调用 LLM，控制成本与预检延迟。
- 为债务/金钱与职场功劳冲突生成可检索的真实查询词。
- 空态话题与关系域一致，不再固定为亲密关系。
- 保持现有 `used_keyword` 契约、三阶段分析、rematch 2 次限制和隐私边界。

**Non-Goals:**

- 不把每次提交都改成 LLM 关系判断。
- 不让 LLM 直接生成自由文本查询词或话题 URL。
- 不引入 `suggested_keyword` 或未实际搜索的“建议词”。
- 不改变 CLI 的 argv、超时、配额、清洗和 rerank 语义。
- 不新增数据库、账号或跨会话存储。
- 不默认在 CI 中执行真实 CLI 召回。

## Decisions

### 1. 关系检测：词表 + 目标模式 + 置信度

把当前「命中或 None」改为带置信度的检测结果：

```python
@dataclass(frozen=True)
class RelationshipDetection:
    context: RelationshipContext | None
    confidence: Literal["high", "low"]
    evidence: str | None
    candidates: list[RelationshipContext]
```

关系词表按「关系标签 → 表面词 → 查询主体」组织：

| 关系标签 | 表面词示例 | 查询主体 |
| --- | --- | --- |
| `friend` | 朋友、好友、好朋友、闺蜜、同学、发小 | 朋友（发小/同学可保留） |
| `work` | 同事、领导、老板、上司、客户、老员工 | 同事或老员工归一化 |
| `family` | 父母、妈妈、爸爸、家人、婆婆、岳父 | 保留原词 |
| `romantic` | 男朋友、女朋友、伴侣、老公、老婆、对象 | 保留原词 |
| `stranger` | 房东、邻居、陌生人 | 保留原词 |

高置信度模式：

```text
我 + 第一人称动作/介词 + 关系词       我借给好朋友 / 我问同事 / 我和领导
我(的) + 关系词                       我朋友 / 我的同事
他/她 是 + 关系词                     他是我朋友
同组/同部门/同公司 + 的 + 角色         同组的老员工
句首关系词 + 冲突谓词                  男朋友一直没有回复
```

低置信度模式：

```text
句号/逗号后的裸提及                    领导听了频频点头
和/与/跟后的关系词                     和朋友吃饭
```

规则：

- 高置信度命中优先于低置信度裸提及。
- 同类型多个候选：取最早出现且证据最完整的主体。
- 不同类型多个候选：进入 LLM 兜底；LLM 失败则询问用户。
- 低置信度单候选：进入 LLM 兜底；LLM 失败则询问用户，不静默使用旁观者。
- 负例：`普通朋友都不如`、`他发小`、`他朋友`、`他的好朋友` 不能自动成为用户关系。

考虑过的替代方案：

- **只扩同义词**：能解决「好朋友」，但不能解决「领导」被误认成目标，且会放大第三方误命中。
- **只加正则，不引入置信度**：无法区分高置信度目标和旁观者，仍会在复杂叙事里认错人。
- **每次提交都调用 LLM**：灵活，但成本、预检延迟和测试不确定性都过高，且对常见明确关系没有收益。

### 2. LLM 关系解析器只做低置信度兜底

新增 `RelationshipResolver` 协议：

```python
class RelationshipResolver(Protocol):
    def resolve(self, facts: str, thoughts: str) -> RelationshipResolution | None: ...
```

调用条件：

```text
确定性高置信度命中
  -> 直接使用，0 次 LLM

确定性低置信度 / 无命中 / 多类型冲突
  -> 调用一次关系解析 LLM
       -> 合法且证据可验证 -> 使用
       -> 低置信度 / 超时 / 非法 JSON / 证据不存在 -> needs_relationship
```

结构化输出：

```json
{
  "relationship_type": "friend",
  "relationship_subject": "好朋友",
  "evidence": "我半年前借给好朋友 5000 块钱",
  "confidence": 0.92
}
```

校验：

- `relationship_type` 必须属于现有枚举。
- `relationship_subject` 必须非空且是 `evidence` 的子串。
- `evidence` 必须能在 `facts` 或 `thoughts` 中找到。
- `confidence` 低于默认阈值 `0.7` 时不采用。
- LLM 调用超时默认 2 秒；失败、非法 JSON 或证据不成立时返回 `needs_relationship`。
- LLM 只拿到这段关系判断所需的输入；日志不记录原始文本或证据。
- 高置信度路径 MUST NOT 调用 LLM；测试用 fake resolver 断言调用次数为 0。

Prompt 要求：

- 只判断「用户与冲突对象」的关系，不判断旁观者、第三方或比较对象。
- 必须返回证据片段，不能只返回关系标签。
- 无法确定时返回 `relationship_type=unknown` 和低置信度，而不是猜测。

考虑过的替代方案：

- **LLM-only**：灵活，但预检延迟、成本、幻觉和测试复杂度都不可控。
- **把关系判断合并进事实提取 Prompt**：事实提取发生在三次分析内部，无法在预检阶段决定是否询问关系；且会让事实层承担关系判断职责。
- **只在结果页让用户改**：能纠错，但明确写出的关系仍要先被追问或先被误判，体验没有改善。

### 3. 冲突域关键词与查询主体归一化

在 `extract_keywords` 中加入跨事实的领域规则，先于逐条事实关键词：

**债务/金钱域**

```text
借入/欠款信号：借给 / 借钱 / 欠钱 / 欠我 / 借了
未还/催还信号：还我 / 没还 / 不还 / 未还 / 赖账 / 拖着 / 手头紧 / 催
两者同时存在 -> <查询主体> 借钱不还
```

**职场功劳域**

```text
成果信号：功劳 / 方案 / 项目 / 框架 / 成果 / 汇报 / 发言
冒领/抢占信号：抢在我前面 / 抢了 / 冒领 / 说成自己 / 框架是我搭的 / 据为己有 / 让新人补充 / 先于我发言
两者同时存在 -> <查询主体> 抢功
```

查询主体归一化：

```text
好朋友 -> 朋友
老员工 -> 同事
其他显式主体 -> 保留原词
```

顺序：

```text
领域规则 -> 逐条事实具体行为 -> 场景标签映射
去重、保持首次出现顺序、最多 3 个
```

负例必须覆盖：

- 「朋友借钱按时还了」不能生成「借钱不还」。
- 「同事分享了方案框架」不能生成「抢功」。
- 抽象词仍然不能进入查询。

考虑过的替代方案：

- **继续堆行为词**：维护成本高，且「借钱 + 还我」「方案 + 框架 + 新人补充」这类组合信号用单字符串无法表达。
- **让 LLM 生成查询词**：召回不可控，且会重新引入前后端词不一致。
- **直接使用原始事实做搜索**：违反当前隐私与关键词契约。

### 4. `anchor_topic` 与前端话题映射

`OkResponse` 与 `AnchorRematchResponse` 增加可选字段：

```python
anchor_topic: Literal[
    "romantic", "family", "work", "friend", "stranger", "general"
] | None = None
```

由后端根据关系上下文计算：

| `anchor_topic` | 关系 | 前端标签 | 搜索 query |
| --- | --- | --- | --- |
| `romantic` | 伴侣/恋人 | 亲密关系与沟通 | `亲密关系 沟通` |
| `family` | 家庭 | 家庭关系与沟通 | `家庭关系 沟通` |
| `work` | 职场 | 职场沟通与边界 | `职场沟通 边界` |
| `friend` | 朋友 | 朋友关系与沟通 | `朋友关系 沟通` |
| `stranger` | 陌生人/房东/邻居 | 人际边界与沟通 | `人际边界 沟通` |
| `general` | 无法判断/旧缓存 | 人际关系与沟通 | `人际关系 沟通` |

规则：

- `relationship_type=unknown`、`needs_relationship`、`error` 时 `anchor_topic=null`，空态不展示话题入口。
- `matched` 与 `no_match` 可以使用 topic；当前空态只在 `no_match` 使用。
- 旧缓存缺少 `anchor_topic` 时前端回退 `general`。
- 前端仍用 `zhihuSearchUrl()` 构造 URL；后端只返回枚举，不返回 URL。
- rematch 后后端重新计算 topic，前端随响应更新。

考虑过的替代方案：

- **前端从 facts/used_keyword 推断**：不改 API，但会与后端关系识别重复，且在没有关键词时无法可靠区分关系。
- **继续固定亲密关系**：实现最省事，但工作/家庭/朋友场景都会推荐错。
- **后端返回完整标签和 URL**：把 UI 文案与 URL 固化进 API，耦合过强。

### 5. 接口与调用顺序

```text
POST /api/intake/validate
  -> 危机 / 空事实 / 推断词（确定性，最高优先级）
  -> 确定性关系检测
       -> 高置信度：直接 ok
       -> 低置信度：LLM resolver
            -> 成功：ok
            -> 失败/低置信度：needs_relationship
```

`/api/analyses` 复用同一 `decide` 逻辑。resolver 通过 app state 注入，测试用 fake；预检不再直接调用模块级纯函数而无法注入依赖。

分析完成后：

```text
run_analysis
  -> anchor_index_service.build(relationship=...)
  -> anchor_topic = topic_for(relationship.type)
  -> OkResponse(anchor_topic=...)
```

rematch：

```text
relationship resolved
  -> anchor_index_service.build(...)
  -> AnchorRematchResponse(anchor_topic=topic_for(relationship.type))
```

### 6. 测试策略

- 关系词表与目标归属：`好朋友`、`老员工`、`领导` 旁观、`普通朋友都不如`、`他发小`、`他朋友`。
- LLM 兜底：高置信度不调用；模糊输入调用一次；证据不存在、低置信度、超时、非法 JSON 都回退 `needs_relationship`。
- 关键词：借钱不还、职场抢功、查询主体归一化、负例不误报、最多 3 个、抽象词过滤。
- API：`anchor_topic` 在 `/api/analyses` 与 rematch 中透传；unknown/error 为 `null`；旧字段兼容。
- 前端：work/friend/general 话题标签与 URL；不再出现固定亲密关系；旧缓存回退 general。
- 真实 CLI：`ZHIHU_CLI_LIVE=1` 时验证 `朋友 借钱不还`、`同事 抢功` 至少各返回 1 条 Answer；默认 CI 跳过。

## Risks / Trade-offs

- [LLM 关系解析仍可能认错目标] → 证据片段必须可在原文找到，置信度阈值 + 失败回退询问；高置信度规则优先。
- [LLM 兜底增加预检延迟] → 只对低置信度输入调用，默认 2 秒超时；超时回退选择器，不阻塞分析主流程。
- [同义词扩张导致第三方/比较句误命中] → 高置信度目标模式优先，裸提及降级，负例测试覆盖。
- [领域关键词误报] → 债务与职场规则都要求「信号 A + 信号 B」同时出现，并加负例；真实 CLI 召回单独验证。
- [查询主体归一化损失细节] → 只归一化明确等价词（好朋友→朋友、老员工→同事），其他主体保留原词。
- [`anchor_topic` 新增字段] → 可选字段，旧客户端/旧缓存回退 `general`，不破坏现有响应。
- [话题映射仍可能不适合混合场景] → 使用关系级映射 + `general` 兜底，不冒充精确推荐。
- [LLM 额外隐私暴露] → 仅在低置信度输入调用，不记录证据或原文；沿用现有 LLM 供应商与隐私边界。

## Migration Plan

1. 先扩展关系词表、目标模式和置信度结果，保持 `needs_relationship` 兼容。
2. 增加 `RelationshipResolver` 协议、fake 与真实 LLM 实现；高置信度路径不调用。
3. 增加债务/职场领域关键词与查询主体归一化。
4. 增加 `anchor_topic` 到后端响应与 rematch。
5. 前端映射话题标签/URL，旧缓存回退 `general`。
6. 更新文档、e2e 与 live CLI 验收。

回滚：

- 关闭 LLM resolver，仅保留确定性词表/模式。
- `anchor_topic` 可被前端忽略并回退 `general`。
- 回退领域关键词规则不影响现有分析响应结构。
- 无数据库迁移。

## Open Questions

无。LLM 仅做低置信度兜底、话题按关系枚举路由、查询主体归一化范围均已确定。

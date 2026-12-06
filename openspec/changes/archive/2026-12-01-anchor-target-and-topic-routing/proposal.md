# Proposal

## Why

两个真实样例暴露了锚点链路的前置问题：

- 用户明确写「我半年前借给好朋友 5000 块钱」，系统仍然返回 `needs_relationship`，因为「好朋友」既不在词表里，也不符合当前的「我 + 关系词」模式。
- 工作样例里，冲突对象是「同组的老员工」，但检测器把后文旁观的「领导」当成关系主体，后续查询和话题推荐都会错位。
- 两个样例的事实都没有命中现有的债务/职场功劳行为词，关键词提取返回空列表，CLI 不执行，最终进入 `no_match`。
- `no_match` 空态的话题按钮硬编码为「亲密关系与沟通」，所以工作冲突也会被推荐到亲密关系话题。

结果是：明确关系被追问、关系对象被误认、真实冲突没有检索词、空态话题与场景不匹配。需要在分析前的关系识别、锚点查询和空态推荐三层一起修正。

## What Changes

- **关系词表与目标归属**：扩展关系标签的同义词（如 `朋友` 覆盖 `朋友 / 好友 / 好朋友 / 闺蜜 / 同学`），增加「我 + 动作/介词 + 关系词」「同组/同部门 + 的 + 角色」等高置信度目标模式；高置信度目标优先于后文旁观的裸提及。
- **LLM 低置信度兜底**：只在确定性规则无法判断、出现多个不同类型候选，或仅有低置信度裸提及时调用 LLM 关系解析器。LLM 输出结构化 `relationship_type`、`relationship_subject`、`evidence`、`confidence`；证据必须能在输入中找到，低置信度或失败时回退到现有 `needs_relationship` 选择器。高置信度输入不调用 LLM。
- **冲突域关键词**：增加债务/金钱冲突（借钱不还、欠钱不还、赖账等）与职场功劳冲突（抢功、冒领、抢在我前面发言等）的确定性识别；将「好朋友」「老员工」等表面词归一化为更适合 CLI 召回的查询主体。
- **锚点话题路由**：`OkResponse` 与 `AnchorRematchResponse` 增加可选的 `anchor_topic`，取值为 `romantic` / `family` / `work` / `friend` / `stranger` / `general`；前端按该值选择话题标签与知乎搜索 URL，不再固定为亲密关系。旧缓存缺少字段时回退为 `general`。
- **测试与验收**：补充关系目标、LLM 兜底 schema/证据校验、债务/职场关键词、话题路由 e2e，以及可选的 `ZHIHU_CLI_LIVE=1` 真实召回测试。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `intake-validation`: 关系上下文澄清从固定模式扩展为「同义词 + 目标归属 + LLM 低置信度兜底」，并明确高置信度目标优先。
- `zhihu-cli-anchor-indexing`: 增加债务/职场功劳关键词域、查询主体归一化、`anchor_topic` 契约与关系化空态话题推荐。

## Impact

- 后端：`relationship.py`、`keyword_extractor.py`、`schemas.py`、`prompts.py`、`api/intake.py`、`api/analyses.py`、`api/anchors.py`、LLM 解析器与配置。
- API：`OkResponse.anchor_topic` 与 `AnchorRematchResponse.anchor_topic` 为新增可选字段，不破坏旧客户端；旧结果按 `general` 处理。
- 前端：`AnalysisResult.tsx`、`anchorTags.ts`、`types.ts`、`globals.css` 与 e2e fixtures。
- LLM：新增一次仅在低置信度关系输入时发生的结构化解析调用；高置信度输入保持零额外调用，失败回退到用户选择关系。
- 测试：关系检测负例与目标归属、LLM resolver fake/超时/证据校验、债务与职场关键词、话题路由 e2e、真实 CLI 召回（默认跳过）。
- 文档：`README.md`、`docs/anchors.md`、`docs/api.md`、`docs/verification.md`。
- 无新增数据库或持久化依赖。

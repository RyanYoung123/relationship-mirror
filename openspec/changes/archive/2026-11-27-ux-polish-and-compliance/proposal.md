# Proposal

## Why

当前体验有四个明显断点：

- 加载过渡只有两句、最短 1.8 秒；后端返回快时遮罩“闪退”，慢时又缺少第三句稳定等待。
- 输入页和结果页没有统一的“清空并重新开始”入口，用户只能刷新或逐项清理。
- 锚点“成功但为空”和“检索异常”都退化成同一种空态，用户无法区分；空态也缺少更有价值的知乎话题引导。
- 输入页没有可查看的数据与隐私说明，用户不知道输入、结果和知乎索引分别如何处理。

本变更只做 UX 与合规层优化，不改变分析流水线、语义重排或锚点数据契约的核心逻辑。

## What Changes

- **加载时间轴**：保留三句原文，按 0–1.5s / 1.5–3.5s / 3.5s–返回 三段时间轴展示；第三句带省略号呼吸动画；遮罩最短展示 4.5 秒。
- **全局重置**：输入页和结果页角落增加极简「清空并重新开始」；清空输入、回到 `intake`、清除本地分析结果缓存，但保留 `mirror:splash-seen`。
- **锚点空态/异常区分**：
  - 成功但为空：显示“暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。”，突出话题推荐按钮，弱化直搜。
  - 检索异常：不显示错误码或红色警告，显示固定的加粗善意降级文案；事实层与行动卡照常渲染。
  - 后端 `anchor_status` 增加 `error`，与 `no_match` 区分。
- **隐私与合规**：输入页底部增加「数据与隐私说明」入口；弹窗带背景模糊，展示三条固定声明，底部仅一个「我知道了」。结果缓存不跨刷新恢复，刷新后回到输入页并清除 `mirror:last-result`，继续保留 `mirror:splash-seen`。
- **结果页出口约束**：保留「再看一遍 / 补充信息 / 回到现实」三个主出口；角落重置是辅助控制，不构成聊天或第四个分析出口。

## Capabilities

### New Capabilities

- `privacy-and-session-controls`: 全局重置、刷新即焚与隐私说明弹窗。

### Modified Capabilities

- `empathetic-reception`: 提交后的三句时间轴、最短 4.5 秒与第三句呼吸动画。
- `action-and-exit`: 允许结果页角落的重置控制，同时保留三个主出口和无聊天输入约束。
- `zhihu-cli-anchor-indexing`: 区分空结果与检索异常；空态话题推荐；`anchor_status=error`。

## Impact

- 前端：`EmpathyTransition.tsx`、`page.tsx`、`IntakeForm.tsx`、`AnalysisResult.tsx`、新增 ResetControl / PrivacyNotice 组件、`globals.css`、e2e。
- 后端：`schemas.py` 的 `anchor_status` 增加 `error`；`anchor_index.py` 在 CLI/重排异常时返回 error 状态；API/rematch 透传。
- API：`anchor_status` 枚举扩展；空态/异常态前端行为变化；无新增公开数据字段。
- 测试：加载时间轴、最短停留、重置、锚点空态/异常、隐私弹窗。
- 文档：README、`docs/anchors.md`、`docs/api.md`、`docs/verification.md`。
- 依赖：无新增依赖。

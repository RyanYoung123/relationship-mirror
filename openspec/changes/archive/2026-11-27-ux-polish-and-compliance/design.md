# Design

## Context

参见 `proposal.md`。当前实现有四个断点：

1. `web/components/EmpathyTransition.tsx` 只渲染两句，0.8s 切走第一句、1.8s 调用 `onComplete`；`web/app/page.tsx` 在 2.0s 把视图切到独立的 `waiting`，导致遮罩被卸载重建，时间轴中断。最短展示只有 `1800ms`。
2. `IntakeForm` 的 `facts` / `thoughts` 是组件内部状态，结果页与输入页都没有统一重置入口。
3. `anchor_status` 只有 `matched | no_match | needs_relationship`；CLI 或 rerank 技术异常被归为 `no_match`，前端无法区分「成功但为空」与「连接失败」。
4. 隐私说明只有常驻一句定位声明；没有可查看的数据处理说明，且结果缓存会在刷新后恢复，与「刷新即焚」不一致。

本变更只改加载节奏、前端状态边界、锚点状态语义与隐私展示；不改变三阶段分析、语义重排算法、rematch 2 次限制与结果页三个主出口。

## Goals / Non-Goals

**Goals:**

- 三句文案严格按 0–1.5s / 1.5–3.5s / 3.5s–返回 展示，第二句完整占用 2.0 秒。
- 遮罩总展示时长不早于 4.5 秒，且不晚于「接口返回」与「4.5 秒」中的较晚者。
- 输入页与结果页角落提供同一个「清空并重新开始」，清空输入、回到 intake、清除结果缓存，保留 Splash 标记。
- 后端用 `anchor_status=error` 表达技术异常；前端对 `no_match` 与 `error` 使用不同文案、不同交互。
- 空态突出「亲密关系与沟通」知乎话题入口，弱化直搜。
- 输入页底部提供隐私说明弹窗，背景模糊，三条固定声明，唯一关闭按钮。
- 让「刷新即焚」与真实存储行为一致。

**Non-Goals:**

- 不新增聊天、AI 陪伴或第四个分析出口。
- 不改变 `used_keyword` 契约，不引入 `suggested_keyword`。
- 不重跑分析来修复锚点；rematch 仍只跑关键词、CLI、rerank，且最多 2 次/分析。
- 不新增账号、服务端会话或持久化数据库。
- 不改变危机短路、止损、补充信息与「回到现实」流程。
- 不修改三句文案本身。

## Decisions

### 1. 单一加载时间轴，父组件只负责等待

`EmpathyTransition` 从「播完两句话就回调」改为「持续渲染完整三句时间轴，由父组件决定何时卸载」。

常量放在组件内并导出，父组件复用最短时长：

```ts
export const EMPATHY_MIN_VISIBLE_MS = 4500;
const LINE_1_EXIT_AT_MS = 1500;
const LINE_2_ENTER_AT_MS = 1500;
const LINE_2_EXIT_AT_MS = 3500;
const LINE_3_ENTER_AT_MS = 3500;
const FADE_MS = 400;
```

| 时间 | 画面 | 约束 |
| --- | --- | --- |
| 0.0s | 第一句淡入「我看到了你的委屈。」 | 0.0–1.5s 为第一句区间 |
| 1.5s | 第一句淡出，第二句淡入「现在，让我们看看，除了你的推测，那些可观察的事实是什么。」 | 第一句区间结束 |
| 1.5–3.5s | 第二句保持 | 正好 2.0s |
| 3.5s | 第二句淡出，第三句淡入「正在整理事实与推演...」 | 第三句保持到卸载 |
| max(接口返回, 4.5s) | 遮罩卸载 | 4.5s 是底线，不是上限 |

第三句实现为文本 + 独立省略号节点：

```tsx
<p data-testid="empathy-line-3">
  正在整理事实与推演
  <span className="empathy-dots" aria-hidden="true">...</span>
</p>
```

`.empathy-dots` 使用 2.4s 无限循环的透明度动画：

```css
@keyframes empathy-dots-breathe {
  0%, 100% { opacity: 0.25; }
  50% { opacity: 1; }
}
```

`prefers-reduced-motion: reduce` 时关闭淡入淡出与呼吸动画，但 1.5s / 3.5s / 4.5s 的时间点不变。

父组件等待逻辑：

```ts
const startedAt = Date.now();
setView({ kind: "confirming" });

const outcome = await analyze(input)
  .then((data) => ({ data }))
  .catch((error) => ({ error }));

const remaining = EMPATHY_MIN_VISIBLE_MS - (Date.now() - startedAt);
if (remaining > 0) {
  await delay(remaining);
}

if ("error" in outcome) {
  applyError(outcome.error, input);
} else {
  applyResponse(outcome.data);
}
```

- 接口 2s 返回：继续渲染第三句到 4.5s，再进入结果页。
- 接口 6s 返回：第三句从 3.5s 持续到 6s，接口返回即卸载，不额外等待。
- 接口抛错：同样等到 4.5s，再显示 `ErrorNotice`，避免错误页闪一下。
- `needs_relationship` 在预检阶段返回时不进入遮罩；若在 `/api/analyses` 阶段返回，则按同一 4.5s 底线后进入关系选择器。
- 删除 `View` 中的 `waiting` 分支、`EMPATHY_WAITING_AT_MS` 与独立等待遮罩，避免两个组件各自管理时间。

考虑过的替代方案：

- **保留 `waiting` 视图，只把时间点调大**：仍会在 2s 卸载 `EmpathyTransition`，第三句无法从 3.5s 连续播放到接口返回。
- **组件内部 4.5s 后自行 `onComplete`**：无法表达「接口 6s 才返回」，组件不能替父组件决定卸载。
- **接口返回后立刻卸载**：不满足最短 4.5s。

### 2. 重置的状态边界

新增 `ResetControl` 组件，文字固定为「清空并重新开始」，`data-testid="reset-control"`，在 `intake` 与 `result` 视图渲染。

重置只做四件事：

```ts
clearWaitingTimer();
clearResult();                 // 只删 mirror:last-result
setIntakeKey((key) => key + 1); // 重挂载 IntakeForm，清空 textarea
setView({ kind: "intake" });
```

- **MUST NOT** 调用 `clearSplashSeen()`，因此 `mirror:splash-seen` 保持不变。
- **MUST NOT** 调用 `/api/analyses`、`/api/intake/validate` 或 rematch。
- 输入页重置通过 `key={intakeKey}` 重挂载 `IntakeForm`，避免把两个 textarea 提升到页面层；这是唯一会重挂载表单的场景。
- 结果页重置按钮放在 `ResultActions` 之外，因此 `data-testid="result-actions"` 内仍然只有「再看一遍 / 补充信息 / 回到现实」三个按钮。
- 重置入口是辅助控制：不打开聊天、不新增分析出口、不写入服务端。

结果页布局：

```text
[角落：清空并重新开始]

分析结果
...
[再看一遍] [补充信息] [回到现实]
```

视觉上使用次级文本按钮，固定在页面右上角或内容区右上角，不使用主色填充，避免与三个主出口竞争。

### 3. `anchor_status=error` 的服务端语义

`AnchorStatus` 扩展为：

```python
AnchorStatus = Literal["matched", "no_match", "needs_relationship", "error"]
```

`OkResponse.anchor_status` 与 `AnchorRematchResponse.anchor_status` 同步扩展。

状态判定表：

| 条件 | status | used_keyword | anchor_keywords | anchor_indexes | CLI |
| --- | --- | --- | --- | --- | --- |
| 关系 unknown | `needs_relationship` | `null` | `[]` | `[]` | 不调用 |
| 没有可提取关键词 | `no_match` | `null` | `[]` | `[]` | 不调用 |
| 配额耗尽 | `no_match` | `null` | 已提取词 | `[]` | 不调用 |
| CLI 抛错 / 超时 / 非 0 / 输出不可解析 | `error` | 实际尝试的查询词 | 已提取词 | `[]` | 调用并失败 |
| rerank 抛错 / 超时 / 返回非法结构 | `error` | 实际查询词 | 已提取词 | `[]` | 调用成功 |
| CLI 与 rerank 成功，保留候选 | `matched` | 实际查询词 | 已提取词 | 非空 | 调用 |
| CLI 与 rerank 成功，全部丢弃 | `no_match` | 实际查询词 | 已提取词 | `[]` | 调用 |

实现点：

- `anchor_index.py` 的两个 `except` 分支从 `status="no_match"` 改为 `status="error"`。
- 异常仍记录不含 stdout/stderr、关键词与正文的警告日志；响应仍是 200，其他分析字段正常返回。
- 配额耗尽不是技术异常，继续使用 `no_match`；不消耗一次 CLI 调用。
- `used_keyword` 在 `error` 时保留，便于日志与调试，但前端 `error` 态 MUST NOT 展示直搜入口。
- 旧客户端/旧缓存没有 `anchor_status` 时继续按 `no_match` 处理。
- rematch 路由直接透传 `AnchorIndexResult.status`，不新增映射。

考虑过的替代方案：

- **前端根据「索引为空 + 无 used_keyword」猜异常**：无法区分「没有关键词」与「CLI 失败」，会把正常空态误报成异常。
- **使用 HTTP 5xx 表达锚点异常**：会触发整页错误页，违背「事实层与行动卡正常渲染」。
- **新增 `anchor_error` 布尔字段**：多一个与状态机重叠的字段，容易组合出非法状态。

### 4. 前端锚点四态

`AnalysisResult` 的锚点区域按状态优先渲染，而不是先看 `indexes.length`：

```text
relationshipOpen         -> RelationshipPicker
needs_relationship       -> 「先补充关系...」+「补充关系后再匹配」
error                    -> 固定加粗降级文案，无直搜
matched / indexes > 0    -> 「有人走过类似的路」+ 索引面板
no_match + used_keyword  -> 新空态主句 + 话题推荐按钮 + 次级直搜
no_match + 无 used_keyword -> 新空态主句 + 话题推荐按钮
```

空态文案固定为：

```text
暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。
```

空态交互：

- 主按钮：`data-testid="anchor-topic-cta"`，文字「去「亲密关系与沟通」看看」，使用高亮描边或浅色底，优先级高于直搜。
- 次按钮：仅当 `used_keyword` 非空时显示，`data-testid="anchor-index-fallback"`，文字 `去知乎搜索「<used_keyword>」`，使用弱化的下划线文本样式。
- `used_keyword` 为空时 MUST NOT 渲染任何直搜按钮。
- 话题入口与直搜都通过 `openInNewTab` 打开，不在当前页嵌入知乎内容。

异常态文案固定为三行，整体加粗，`data-testid="anchor-index-error"`：

```text
暂时无法连接真实世界。
但在向外寻找答案之前，请先看看镜子里的自己。
因为别人的经历只是参考，而你对自己诚实的觉察，才是改变这一切的起点。
```

异常态约束：

- MUST NOT 出现错误码、堆栈、HTTP 状态、红色警告、`role="alert"` 或直搜按钮。
- 使用普通文本色，不使用 `--warn` / 红色。
- 事实层、替代视角与行动卡照常渲染；锚点区域只是其中一个降级区块。
- `anchor_status !== "needs_relationship"` 时仍显示「关系不对？修改」，让用户可以在异常后重新选择关系并 rematch。

### 5. 话题推荐 URL

新增：

```ts
export const ZHIHU_RELATIONSHIP_TOPIC_QUERY = "亲密关系 沟通";

export function zhihuRelationshipTopicUrl(): string {
  return zhihuSearchUrl(ZHIHU_RELATIONSHIP_TOPIC_QUERY);
}
```

结果：

```text
https://www.zhihu.com/search?type=content&q=%E4%BA%B2%E5%AF%86%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A
```

选择理由：

- 不使用硬编码 `topic/<id>`：知乎话题 ID 不稳定，实测部分旧 ID 已返回 404；错误的话题页比搜索页更伤信任。
- 复用已验证的 `zhihuSearchUrl` 构造器与 `zhihu.com` 主机约束，点击由浏览器打开，不做服务端抓取。
- 该 URL 的编码由单元测试锁定，避免中文空格编码漂移。
- 用「亲密关系与沟通」作为策划好的话题查询，而不是用户原关键词；用户原关键词只出现在次级直搜里。

验证口径：知乎对无浏览器指纹的服务端请求返回 403，因此不以 `curl` 200 作为验收；以「URL 与现有搜索构造器一致 + Playwright 点击后 `window.open` 收到该 URL」作为验收。

### 6. 隐私说明弹窗

新增 `PrivacyNotice` 组件，触发器放在 `IntakeForm` 底部、常驻 `DisclaimerFooter` 之上：

```text
[开始分析]
数据与隐私说明
```

- 触发器：`data-testid="privacy-open"`，文字「数据与隐私说明」，次级下划线文本按钮。
- 弹窗：`role="dialog"`、`aria-modal="true"`、`aria-labelledby` 指向标题。
- 背景：`position: fixed; inset: 0; backdrop-filter: blur(10px); background: rgba(247, 246, 243, 0.62);`。
- 三条声明使用有序列表，固定文案：
  1. 不保存输入：您的倾诉仅用于本次分析，从不存储。
  2. 刷新即焚：分析结果仅在当前会话有效，关闭即销毁。
  3. 索引与跳转：答主经历来自知乎索引，点击将跳转至知乎原帖阅读。
- 底部只有 `data-testid="privacy-close"` 一个按钮，文字「我知道了」；没有「取消」「同意」「设置」等第二个按钮。
- Escape 可关闭；点击遮罩空白处可关闭；关闭后焦点回到触发器。
- 打开时锁定 `body` 滚动；关闭时恢复。
- 弹窗打开/关闭不卸载 `IntakeForm`，因此已填写的 `facts` / `thoughts` 保持不变，也不会触发任何请求。

### 7. 让「刷新即焚」成立

当前 `page.tsx` 在挂载时调用 `loadResult()`，刷新后会恢复上一次结果；`sessionStorage` 也会保留 `mirror:last-result`。这与新文案「刷新即焚」冲突。

决策：

- 移除挂载时的 `loadResult()` 恢复逻辑。
- 挂载时调用 `clearResult()`，清除上一次页面会话遗留的 `mirror:last-result`。
- 结果仍可在当前页面内通过 React state 展示；`saveResult()` 保留为当前会话缓存，供重置/退出路径显式清理与测试断言。
- `mirror:splash-seen` 完全不参与重置，继续由 `SplashScreen` 管理。

这样：

```text
刷新页面 -> 不恢复旧结果，旧 mirror:last-result 被清除
关闭标签页 -> sessionStorage 随会话销毁
点击「清空并重新开始」 -> 清空输入 + 删除 mirror:last-result，保留 mirror:splash-seen
```

考虑过的替代方案：

- **保留刷新恢复，弱化文案**：用户已固定三条声明，不能改文案。
- **改用纯内存存储并删除 `mirror:last-result`**：更彻底，但与「清除 `mirror:last-result`」的明确要求冲突，也会让现有存储断言失效。
- **在 `pagehide` 时清除**：依赖浏览器事件可靠性，刷新与崩溃场景不一致；挂载时清除更确定。

### 8. 结果页出口不变

`action-and-exit` 的三个主出口保持不变：

```text
再看一遍 / 补充信息 / 回到现实
```

角落的「清空并重新开始」：

- 不放进 `ResultActions`，不计入三个主出口。
- 不产生聊天输入，不打开对话。
- 只执行本地状态重置，不请求后端。
- e2e 继续断言 `result-actions` 内恰好 3 个按钮，同时单独断言重置入口存在。

## Risks / Trade-offs

- [固定 4.5 秒让快接口显得慢] → 这是用户明确要求；用第三句呼吸动画承接等待，而不是空白或 Spinner。
- [第三句在接口已返回后仍展示约 1 秒] → 属于最短展示底线，不是加载欺骗；文案是「正在整理事实与推演...」，与结果页衔接自然。
- [慢接口下第三句可能停留很久] → 呼吸动画提供生命感；不增加虚假进度条。
- [把刷新恢复移除属于行为变化] → 与隐私文案一致，且现有规范只要求结果存活于当前会话；记录在 README 与 verification。
- [`error` 是新增枚举值] → 前端默认值仍为 `no_match`，旧缓存兼容；其他消费者需要认识第四个值。
- [CLI 异常时仍保留 `used_keyword`] → 仅用于诊断，前端 error 态不展示直搜；日志仍不记录关键词。
- [话题入口使用搜索页而非话题 ID 页] → 避免死链；按钮文案仍明确是「亲密关系与沟通」话题推荐。
- [重置按钮增加第四个按钮] → 放在 `result-actions` 外并弱化样式；规范已明确它是辅助控制，不构成第四出口。
- [空态话题推荐可能仍不精准] → 它只是推荐入口，不冒充锚点匹配结果；直搜保持次级。

## Migration Plan

1. 先改加载时间轴与父组件等待逻辑，删除 `waiting` 视图；更新 `empathy-transition.spec.ts`。
2. 加 `ResetControl`、`intakeKey` 与挂载时 `clearResult()`；更新存储断言。
3. 后端扩展 `anchor_status=error`，异常分支改为 `error`，配额仍为 `no_match`；补 API 透传测试。
4. 前端锚点四态与空态/异常文案；加话题 URL 与交互。
5. 加 `PrivacyNotice` 与弹窗样式/可访问性。
6. 更新文档与全量回归。

回滚：

- 加载：恢复 `waiting` 视图与 `1800ms` 常量。
- 重置：移除入口，不影响数据。
- 锚点：`error` 分支改回 `no_match`；前端保留 `error` 分支也不会被触发。
- 隐私：移除弹窗组件；恢复 `loadResult()` 与刷新恢复。
- 无数据迁移，无数据库变更。

## Open Questions

无。时间轴、4.5s 底线、重置边界、`error` 语义、话题 URL 形式与刷新即焚行为均已确定。

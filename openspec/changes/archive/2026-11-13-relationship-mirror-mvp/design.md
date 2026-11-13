# Design: 照见（Mirror）关系分析 MVP

## Context

见 `proposal.md`。当前仓库只有空的 Python 包 `src/hackathon_code/`，没有任何 Web 服务、前端或 LLM 集成；`openspec/specs/` 为空。本次是从零搭建一个单页前端加一个 FastAPI 服务，因此设计重点在于：如何用工程手段保证「事实纯净」「判断可追溯」「分析必然终止」，而不是模型本身多聪明。

约束回顾：三次独立 Prompt 串行、不持久化原始输入、锚点为 3–5 条静态数据、结果页无自由输入。

## Goals / Non-Goals

**Goals:**

- 用结构化输出 + 服务端校验，把 LLM 的「解读污染事实」控制在可检测、可重试的范围内。
- 用状态机保证结果页不存在聊天入口，补充信息一定是全新分析。
- 让每条验收证据都有可自动化的检查点（mock LLM 调用计数、DOM 断言、JSON 字段校验）。
- 在无数据库、无账号的前提下完成会话内止损与上一轮行动回显。

**Non-Goals:**

- 不做多轮对话记忆、账号、历史列表。
- 不做锚点内容的 CMS 或实时抓取；不做答主咨询的实际下单流程（仅按钮与置灰态）。
- 不做多语言、多模态、流式输出。
- 不在 MVP 引入向量数据库；相似度在进程内计算。

## Decisions

### 1. 仓库结构：`web/` + `src/mirror_api/`，保留现有包

- `web/`：Next.js（App Router）单页应用，所有交互在一个路由 `/` 内以视图状态切换（intake / analyzing / result / safety / stop-loss），锚点用 Drawer，不做多页面跳转，便于「结果页无输入框」这类断言。
- `src/mirror_api/`：FastAPI 应用，负责输入预处理、三次 LLM 编排、结果校验、锚点过滤与会话止损。`src/hackathon_code/` 保持原样。
- 备选方案：用 Next.js Route Handlers 承担全部后端。放弃原因：需求明确要求 FastAPI，且三次调用编排、关键词短路、结果校验集中在 Python 更易测试与替换模型供应商。

### 2. 三次调用 = 三个请求 + 三份 Prompt + 三套 JSON Schema

- `prompts/fact_extraction.md`、`prompts/interpretation.md`、`prompts/action.md` 各自独立，互不拼接对话历史。
- 事实阶段只接收事实字段；解读阶段接收事实 JSON + 解读字段；行动阶段接收事实 JSON + 解读 JSON + 用户诉求（若来自追问）。
- 每阶段通过 JSON Schema（Pydantic 模型）约束输出；调用方使用 JSON mode / structured outputs，若供应商不支持则做一次解析失败重试。
- 事实 ID 由服务端在解析后重新编号（`E-001`…），不信任模型自报 ID，保证唯一与连续。
- 备选方案：一次调用产出全部分层结果。放弃原因：无法独立验收事实纯净性，且模型会把解读泄漏进事实。

### 3. 事实纯净性：Prompt 约束 + 确定性后置过滤 + 一次纠正重试

- 后置过滤器维护一个推断词/句式词表（故意、根本、从来、总是、就是不想、不在乎、冷暴力、控制欲……），命中条目直接丢弃，不进入事实层。
- 若过滤后事实为空，用纠正 Prompt 重试一次；仍为空则返回可重试错误，不展示空壳结果。
- 解读字段不进入事实 Prompt，从输入端就切断污染源。
- 备选方案：仅依赖 Prompt。放弃原因：验收要求人工检查 JSON 中无动机/性格词汇，单靠 Prompt 无法稳定通过。

### 4. 解读层：服务端校验证据引用，而非信任模型

- 视角数量裁剪到 2–3；`confidence` 限定枚举；`scene_tags` 与预置标签白名单取交集。
- `evidence_ids` 与事实集合求交：全部无效 → 强制 `unsupported: true`；部分无效 → 剔除无效 ID 并保留有效项。
- `unsupported` 不由模型单独决定：无有效证据即置真，防止模型把无据解读标成有据。
- 每个视角由服务端追加 `boundary_notice` 常量，避免模型漏写声明。
- 备选方案：前端根据 `evidence_ids` 是否为空自行判断。放弃原因：前端可被绕过，且 API 响应本身应自洽。

### 5. 解读阶段与「改变对方」诉求：行动层独立判定

- 行动层 Prompt 接收用户原始诉求（仅当来自追问），并输出 `action.type`（question / behavior / boundary_redirect）。
- 服务端对行动文本做禁用短语校验（「回来告诉我」「继续分析」「和我聊」「AI」等），命中则用固定模板重写或重试一次。
- 「改变对方」类诉求由解读/行动 Prompt 标记，服务端返回固定引导语，不生成操控性建议。
- 备选方案：在输入页拦截这类诉求。放弃原因：诉求可能隐藏在解读字段里，表单层无法可靠判定。

### 6. 危机检测：本地确定性规则优先，不调用 LLM

- 预处理按顺序执行：空白校验 → 危机词表/正则（自残、自杀、暴力、伤人、不想活、结束生命等）→ 事实字段推断词检测 → 空事实校验。
- 危机命中直接返回 `status: "crisis"`，调用计数为 0；响应只含安全提示与热线，不含任何分析字段。
- 语义层用规则组合（关键词 + 否定/假设语境排除）实现，MVP 不引入额外模型调用，保证「未调用分析接口」可被 mock 精确验证。
- 备选方案：用 LLM 做安全分类。放弃原因：增加一次外部调用，且验收要求证明分析 Prompt 未被调用，规则方案证据更直接。
- 权衡：规则召回有限，后续可在不改变契约的前提下替换为本地分类器。

### 7. 会话与止损：进程内内存 + 仅存指纹

- 服务端为每个浏览器会话生成 `session_id`（HttpOnly Cookie），在内存 `SessionStore` 中保存：提交次数、每次的文本指纹（字符 3-gram 集合的 MinHash/SimHash）、上一轮行动问题、分析结果（TTL 30 分钟）。
- 不保存原始输入文本；相似度用指纹 Jaccard 估计，阈值默认 0.82（环境变量可调）。
- 第 3 次提交且与前两次相似度均超阈值 → `status: "stop_loss"`，不调用 LLM，返回固定文案与上一轮行动问题。
- 「补充信息」在 API 层就是一次新的 `POST /api/analyses`，请求只含新字段；服务端不复用旧结果。
- 备选方案：把历史放前端 localStorage。放弃原因：止损需要服务端在调用 LLM 前拦截，前端状态不可信。
- 权衡：单进程内存意味着多副本部署时会话不共享；MVP 单实例部署，后续换 Redis 不改 API。

### 8. 锚点：静态 JSON + 服务端授权过滤

- `src/mirror_api/data/anchors.json` 存 3–5 条记录：`id`、`excerpt`、`author`、`source_url`、`published_at`、`upvotes`、`license_status`（licensed / unlicensed / pending）、`scene_tags`、`consultation_open`。
- 匹配在服务端完成：只对已授权条目按 `scene_tags` 与视角标签求交，响应只带命中条目；未授权条目的原文与作者不出现在任何响应中。
- 前端拿到的锚点已是白名单数据，面板只渲染原文与元数据，不调用生成接口，从结构上排除「AI 分身」入口。
- 备选方案：前端加载全量 JSON 再过滤。放弃原因：未授权内容会进入客户端，违反「不出现」的要求。

### 9. 前端状态机与可访问性

- 视图状态：`intake → submitting → result | safety | stop_loss | error`。`result` 视图只渲染按钮与只读内容，不含 `input`/`textarea`；「补充信息」把视图切回 `intake` 并清空上一轮状态。
- 事实与解读用双栏布局；点击视角触发事实高亮；低置信度与 `unsupported` 视角使用 `<details>` 默认闭合，`summary` 文案分别为「展开低置信度推演」和「有一点在你的描述中没有直接的事实依据」。
- 常驻页脚显示产品定位声明；安全页与止损页复用同一布局组件。
- 所有关键节点加 `data-testid`（`facts-list`、`perspective-*`、`action-card`、`anchor-trigger`、`anchor-drawer`、`no-chat-input` 断言用容器），供 Playwright DOM 断言。

### 10. API 契约：领域状态用 200 表达，协议错误用 4xx

`POST /api/analyses`

请求：`{ facts: string, thoughts: string, followup?: string }`

响应 `200` 的判别联合：

| status | 关键字段 | 说明 |
| --- | --- | --- |
| `ok` | `analysis_id`、`facts[]`、`perspectives[]`、`action`、`anchors[]`、`boundary_notice` | 完整分析，锚点已过滤 |
| `needs_revision` | `code: inference_in_facts`、`message`、`flagged_terms[]` | 未调用 LLM，前端定位并高亮词 |
| `empty_facts` | `message` | 未调用 LLM |
| `crisis` | `message`、`hotlines[]` | 未调用 LLM，不可继续 |
| `stop_loss` | `message`、`previous_action` | 未调用 LLM |

协议层错误（缺字段、超长、非法 JSON）返回 422；上游失败返回 502 且 `retryable: true`。

健康检查 `GET /healthz`；锚点只随 `ok` 响应返回，不提供独立公开列表接口，避免未授权数据暴露面。

### 11. 测试策略

- 后端：pytest + `FakeLLMClient`（记录每次 messages、可注入脏数据），用 `app.dependency_overrides` 注入。验证调用次数、消息隔离、污染过滤、证据交集、止损计数、危机短路时调用数为 0、日志不含原文。
- 前端：Playwright 对 mock API（`page.route`）做 DOM 断言：结果页无 `input[type=text]`/`textarea`、仅三按钮、低置信度默认闭合、锚点抽屉无 AI 按钮、未授权锚点不出现在 DOM。
- 人工检查：用含大量推断词的样本跑一次真实模型，肉眼检查事实 JSON；作为发布前 checklist，不进入 CI。

## Risks / Trade-offs

- **推断词表误伤合法事实**（如「他故意踩了我一脚」中「故意」可能是可观察陈述）→ 提示而非静默拒绝，展示命中词与改写建议；词表只拦截高置信度判断词，并允许用户改写后提交。
- **规则式危机检测漏检**（隐喻表达）→ 词表覆盖口语与常见隐喻，保留人工红队用例；后续可替换为本地分类器而不改契约。
- **相似度阈值误判**（用户确实补充了新信息却被止损）→ 仅在第 3 次且与两次历史都高度相似时触发；阈值可配置；止损页保留「把这个问题问出来」以保留行动出口。
- **模型忽略 JSON Schema** → 解析失败重试一次，再失败返回 502；不允许把非结构化文本直接展示。
- **事实过滤器删掉过多事实** → 纠正重试一次，仍为空则报错而非展示空分析，避免用户误以为「没有事实」。
- **无持久化导致刷新丢失结果** → 结果放前端 `sessionStorage`，明确告知仅当前会话；不做服务端恢复。
- **单实例内存会话** → MVP 限定单副本部署；扩容时替换 `SessionStore` 实现（Redis），API 不变。
- **锚点授权状态过期** → `anchors.json` 带 `license_status` 与复核日期字段，发布前人工复核；未授权默认不渲染。

## Migration Plan

绿地项目，无数据迁移。部署顺序：先起 FastAPI（`uvicorn`），再起 Next.js 并配置 `NEXT_PUBLIC_API_BASE`；回滚即下线前端入口，后端无持久化状态需要清理。上线前完成锚点授权复核与危机词表评审。

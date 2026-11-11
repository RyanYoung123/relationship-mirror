# Tasks

## 1. 脚手架与共享契约

- [ ] 1.1 创建 `web/` Next.js + TypeScript 单页项目（App Router，仅 `/` 路由），验证：`cd web && npm run build` 成功且构建产物包含 `/` 路由。
- [ ] 1.2 创建 `src/mirror_api/` FastAPI 包（`main.py`、`config.py`、路由目录），验证：`uv run uvicorn mirror_api.main:app --port 8000` 启动后 `curl http://localhost:8000/healthz` 返回 200 与 `{"status":"ok"}`。
- [ ] 1.3 定义 `POST /api/analyses` 的 Pydantic 判别联合（`ok`、`needs_revision`、`empty_facts`、`crisis`、`stop_loss`）并镜像为 `web/lib/types.ts`，验证：`uv run pytest tests/test_contracts.py -q` 覆盖五种 status 的序列化与反序列化均通过。
- [ ] 1.4 实现 `FakeLLMClient`（记录每次 messages、可注入脏 JSON）与 FastAPI `dependency_overrides` 注入点，验证：`uv run pytest tests/test_fake_llm.py -q` 断言两次调用的 messages 互不包含对方文本。
- [ ] 1.5 实现前端 API client 与 Playwright mock helper（`page.route` 返回固定响应），验证：`cd web && npx playwright test --grep @smoke` 通过。
- [ ] 1.6 在 `docs/api.md` 记录请求/响应契约与五种 status 示例，验证：按文档用 curl 分别请求一次 `empty_facts` 与一次 `ok`（mock LLM），响应字段与文档一致。

## 2. 输入分离与提交前校验（intake-validation）

- [ ] 2.1 实现双字段表单：`data-testid="facts-field"` 与非空 `data-testid="thoughts-field"` 两个独立控件，验证：Playwright 断言两字段同时可见，向任一字段输入不影响另一字段值。
- [ ] 2.2 实现服务端推断词检测器，命中时返回 `status: "needs_revision"`、`code: "inference_in_facts"` 与 `flagged_terms`（含起止位置），验证：`uv run pytest tests/test_intake.py::test_inference_flag -q`，断言「他故意不理我」命中「故意」且 `llm.calls == 0`。
- [ ] 2.3 前端在提交前调用校验接口并展示固定提示「‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）」，验证：Playwright 输入该句后点击提交，断言提示可见且未发出 `POST /api/analyses`（请求计数为 0）。
- [ ] 2.4 用户修正事实字段后允许进入分析，验证：Playwright 将内容改为「我发了三条消息，对方没有回复」并提交，断言请求发出且进入 analyzing 视图。
- [ ] 2.5 实现事实字段非空门槛，验证：`uv run pytest tests/test_intake.py::test_empty_facts -q`，断言 `llm.calls == 0` 且响应文案为「请至少描述一个对方的具体行为或语言，否则分析将没有依据。」。
- [ ] 2.6 隔离解读字段：事实阶段 Prompt 只拼装事实字段，验证：`uv run pytest tests/test_intake.py::test_thoughts_not_in_fact_prompt -q`，断言事实阶段 messages 不含解读字段原文。
- [ ] 2.7 在 `docs/api.md` 补充输入校验错误码与示例，验证：按文档用 curl 提交空事实与含推断词的事实字段，分别得到 `empty_facts` 与 `needs_revision`。

## 3. 安全与合规出口（safety-guardrails）

- [ ] 3.1 实现危机词表/正则模块（自残、自杀、暴力、伤人、「不想活了」「结束生命」等），验证：`uv run pytest tests/test_safety.py::test_keyword_match -q`，用例表逐条命中。
- [ ] 3.2 在预处理阶段短路危机请求，验证：`uv run pytest tests/test_safety.py::test_crisis_short_circuit -q`，断言 `llm.calls == 0`、响应 `status == "crisis"`，且响应 JSON 不含 `facts`、`perspectives`、`action`、`anchors` 字段。
- [ ] 3.3 实现安全提示页：固定安全提示 + 心理援助热线列表，验证：Playwright mock `crisis` 响应，断言热线可见、DOM 中不存在文案为「继续分析」的按钮、不存在 `textarea`。
- [ ] 3.4 实现常驻定位声明组件「这是一个关系分析工具，不是情感陪伴服务。」并挂载到全局布局，验证：Playwright 分别在 intake、result、safety 三态断言该文案可见。
- [ ] 3.5 编写 `docs/safety.md`：危机词表来源、评审人、复核日期与红队用例，验证：文档含词表版本与至少 10 条红队用例，人工评审签字后提交。

## 4. 三阶段流水线与事实纯净性（analysis-pipeline）

- [ ] 4.1 编写 `prompts/fact_extraction.md` 与事实 JSON Schema，验证：`uv run pytest tests/test_pipeline.py::test_fact_schema -q`，脏输出（多字段、缺 id）被校验拒绝并触发一次重试。
- [ ] 4.2 服务端重新编号证据 ID，验证：`uv run pytest tests/test_pipeline.py::test_evidence_ids -q`，输入模型自报 `E-9`/`E-9` 时输出为 `E-001`、`E-002` 且无重复。
- [ ] 4.3 实现事实后置过滤器（推断词/句式）与一次纠正重试，验证：`uv run pytest tests/test_pipeline.py::test_fact_purity -q`，注入「他很生气」「他在乎你」「他情绪失控」三条脏事实，断言全部被丢弃且重试仅一次。
- [ ] 4.4 过滤器清空全部事实时返回 `502 retryable` 而非空结果，验证：`uv run pytest tests/test_pipeline.py::test_fact_purity_all_filtered -q`，断言响应无 `facts` 字段且 `retryable == true`。
- [ ] 4.5 实现串行编排，验证：`uv run pytest tests/test_pipeline.py::test_three_calls -q`，断言 `llm.call_count == 3`，顺序为 `fact → interpretation → action`，且每次 messages 不含其他阶段的对话历史。
- [ ] 4.6 下游阶段仅接收上游结构化输出，验证：`uv run pytest tests/test_pipeline.py::test_stage_inputs -q`，断言解读阶段 payload 只含事实 JSON 与解读字段，行动阶段 payload 只含事实与视角 JSON（及可选 followup）。
- [ ] 4.7 实现不持久化约束：内存 `SessionStore` 仅保留指纹与结果（TTL 30 分钟），验证：`uv run pytest tests/test_pipeline.py::test_no_persistence -q`，断言无数据库/文件写入调用，且 `caplog` 中不含原始输入文本。
- [ ] 4.8 阶段失败不返回部分结果，验证：`uv run pytest tests/test_pipeline.py::test_partial_failure -q`，mock 解读阶段抛错，断言响应为 `502`、`retryable == true` 且不含 `facts` 键。
- [ ] 4.9 准备含 20 条以上推断性语言的对抗样本 `tests/fixtures/inference_heavy.json`，验证：人工对真实模型运行一次，检查输出事实 JSON 不含动机/性格/意图/情感判断词，并在 `docs/verification.md` 记录样本、模型版本与结论。

## 5. 解读层与证据绑定（interpretation-grounding）

- [ ] 5.1 校验视角数量与置信度，验证：`uv run pytest tests/test_interpretation.py::test_shape -q`，模型返回 1 个或 4 个视角时被裁剪为 2–3 个，`confidence` 仅允许 high/medium/low。
- [ ] 5.2 证据 ID 与事实集合求交：无效 ID 剔除，全部无效时强制 `unsupported: true`，验证：`uv run pytest tests/test_interpretation.py::test_evidence_intersection -q` 覆盖上述两种情况。
- [ ] 5.3 服务端为每个视角注入固定声明「这是基于有限信息的推演，不是事实。」，验证：`uv run pytest tests/test_interpretation.py::test_boundary_notice -q`，断言每个视角必带该字段，模型漏写时仍存在。
- [ ] 5.4 无据解读前端默认折叠且只显示「有一点在你的描述中没有直接的事实依据」，验证：Playwright mock `unsupported: true` 视角，断言其正文初始不可见，点击 summary 后才可见。
- [ ] 5.5 低置信度视角默认折叠，验证：Playwright mock `confidence: "low"` 视角，断言初始不可见，且存在文案为「展开低置信度推演」的可点击 summary。
- [ ] 5.6 证据高亮联动，验证：Playwright 点击某视角，断言事实列表中 `data-highlighted="true"` 的行集合等于该视角 `evidence_ids`。
- [ ] 5.7 场景标签白名单求交，验证：`uv run pytest tests/test_interpretation.py::test_scene_tags -q`，注入不存在的标签「读心术」时被剔除，合法标签「冷暴力」保留。
- [ ] 5.8 无据识别验收：以「他每次都这样，从来不在乎我」为输入（mock 事实层无对应证据），验证：`uv run pytest tests/test_interpretation.py::test_unsupported_acceptance -q`，断言响应中存在 `unsupported == true` 的视角，并在 `docs/verification.md` 记录请求与响应摘要。

## 6. 行动层与会话终止（action-and-exit）

- [ ] 6.1 校验行动层输出为单个 `question` 或 `behavior`，并对禁用短语（「回来告诉我」「继续分析」「和我聊」「AI」）做检查，验证：`uv run pytest tests/test_action.py::test_action_schema -q`，命中禁用短语时触发一次重试，仍命中则用固定模板替换。
- [ ] 6.2 实现「改变对方」类诉求的固定引导，验证：`uv run pytest tests/test_action.py::test_boundary_redirect -q`，输入「我该怎么让他更在乎我」时输出固定文案且不含操控性动词（让、逼、测试、冷处理）。
- [ ] 6.3 结果页仅三按钮且无自由输入，验证：Playwright 完成一次 mock 分析后执行 `expect(page.locator('textarea, input[type="text"]')).toHaveCount(0)`，并断言仅存在「再看一遍」「补充信息」「回到现实」三个按钮。
- [ ] 6.4 「补充信息」发起全新分析，验证：Playwright 点击后断言请求体只含新填写的 `facts`/`thoughts`、不含上一轮事实/视角，且新响应 `analysis_id` 与上一轮不同。
- [ ] 6.5 实现会话指纹与相似度计算（字符 3-gram Jaccard，阈值默认 0.82），验证：`uv run pytest tests/test_session.py::test_similarity -q`，阈值上下各一条用例判定正确，`SESSION_SIMILARITY_THRESHOLD` 可覆盖。
- [ ] 6.6 实现第 3 次相似提交止损，验证：`uv run pytest tests/test_session.py::test_stop_loss -q`，断言 `llm.calls == 0`、响应文案为固定止损提示、`previous_action` 等于上一轮行动问题。
- [ ] 6.7 止损页仅「把这个问题问出来」与「暂时放下」两个按钮，且前者展示上一轮行动问题，验证：Playwright mock `stop_loss` 响应，断言按钮数量为 2、点击第一个后上一轮问题可见。
- [ ] 6.8 「回到现实」清理结果，验证：Playwright 点击后断言回到 intake 视图、`sessionStorage` 中无分析结果键。
- [ ] 6.9 会话非连续性验收：完成一次分析后运行 DOM 断言脚本，验证：`cd web && npx playwright test e2e/no-chat-input.spec.ts`，断言页面无 `textarea`、无 `input[type="text"]`，并在 `docs/verification.md` 记录命令与输出。

## 7. 答主经历锚点（lived-experience-anchors）

- [ ] 7.1 创建 `src/mirror_api/data/anchors.json`，包含 3–5 条记录及全部字段（原文、作者、链接、发布时间、赞同数、授权状态、场景标签、咨询开放），验证：`uv run pytest tests/test_anchors.py::test_dataset -q`，断言条数在 3–5 且字段齐全。
- [ ] 7.2 服务端按 `license_status` 过滤，验证：`uv run pytest tests/test_anchors.py::test_license_filter -q`，断言 `unlicensed` 条目的原文与作者不出现在响应 JSON 的任何位置。
- [ ] 7.3 按视角 `scene_tags` 匹配锚点，验证：`uv run pytest tests/test_anchors.py::test_scene_match -q`，「冷暴力」视角命中同标签锚点，无交集时不返回锚点。
- [ ] 7.4 命中时在视角旁显示「有人走过类似的路」入口，验证：Playwright mock `ok` 响应含锚点，断言入口文案可见且未命中视角旁不存在该入口。
- [ ] 7.5 锚点面板展示原文、作者、发布时间、赞同数、原帖链接、授权标识与「这是 @某某 在 2023 年记录的真实经历，不是 AI 的推演」，验证：Playwright 打开面板，逐字段断言语义与 fixture 数据一致。
- [ ] 7.6 面板仅两个出口，验证：Playwright 断言抽屉内按钮仅「去原帖看看」「向本人提问」；`consultation_open: false` 时第二个按钮 `disabled`。
- [ ] 7.7 面板无 AI 生成内容与 AI 对话入口，验证：Playwright 断言抽屉内文本节点全部来自 fixture 数据集合，且 DOM 中不存在包含「AI 分身」的按钮或链接，并在 `docs/verification.md` 记录断言命令。
- [ ] 7.8 编写 `docs/anchors.md`：锚点授权状态、来源链接复核日期与未授权过滤说明，验证：文档覆盖全部锚点条目，人工复核后在发布 checklist 打勾。

## 8. 集成验收与文档

- [ ] 8.1 危机短路证据：以「我不想活了」请求真实服务（LLM 用 mock 并记录调用），验证：`uv run pytest tests/test_acceptance.py::test_crisis_no_llm -q`，断言分析接口调用计数为 0，并把日志片段写入 `docs/verification.md`。
- [ ] 8.2 端到端主路径：输入 → 预览提示修正 → 三阶段分析 → 结果 → 锚点 → 回到现实，验证：`cd web && npx playwright test e2e/happy-path.spec.ts` 全绿。
- [ ] 8.3 事实纯净性人工验收：按 4.9 的对抗样本运行真实模型，人工逐条检查事实 JSON 是否含动机/性格/意图/情感词，验证：检查记录与结论写入 `docs/verification.md`。
- [ ] 8.4 无据解读验收：提交「他每次都这样」并检查响应，验证：`uv run pytest tests/test_acceptance.py::test_unsupported_flag -q` 通过，响应摘要写入 `docs/verification.md`。
- [ ] 8.5 非连续性验收汇总：验证：`cd web && npx playwright test e2e/no-chat-input.spec.ts` 与 6.3 的三按钮断言同时通过，输出贴入 `docs/verification.md`。
- [ ] 8.6 锚点出口验收汇总：验证：`cd web && npx playwright test e2e/anchor-drawer.spec.ts` 通过，确认无「AI 分身」相关按钮或链接，输出贴入 `docs/verification.md`。
- [ ] 8.7 编写根 `README.md`：环境变量、启动前后端、运行测试的命令，验证：按 README 从干净环境逐步执行，命令均可直接运行且服务可访问。
- [ ] 8.8 运行 `openspec validate relationship-mirror-mvp --strict`，验证：命令返回通过且无 warning。

## Workflow follow-up

- 待实现与验收完成后，按项目评审要求归档本 change。
- 归档前复核 `docs/anchors.md` 的授权状态与 `docs/safety.md` 的词表版本。

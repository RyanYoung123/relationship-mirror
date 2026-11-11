# 照见（Mirror）关系分析 MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付一个可运行的单页关系分析工具：双字段输入、三次独立 LLM 串行分析、事实/解读分层展示、静态答主锚点、危机短路与会话止损。

**Architecture:** 前端 `web/` 是 Next.js App Router 单页应用，所有交互通过视图状态机切换，结果视图不含任何文本输入；后端 `src/mirror_api/` 是 FastAPI 服务，按「预处理 → 事实 → 解读 → 行动」编排，所有模型输出经 Pydantic 与服务端规则二次校验后才返回。会话状态只存在进程内存，只保存文本指纹与上一轮行动，不落盘原始输入。

**Tech Stack:** Python 3.13、FastAPI、Pydantic v2、pydantic-settings、OpenAI 兼容 SDK、pytest、ruff、mypy；Next.js 15 + React 19 + TypeScript、Playwright。

**Spec:**
- `openspec/changes/relationship-mirror-mvp/proposal.md`
- `openspec/changes/relationship-mirror-mvp/design.md`
- `openspec/changes/relationship-mirror-mvp/specs/{intake-validation,analysis-pipeline,interpretation-grounding,action-and-exit,safety-guardrails,lived-experience-anchors}/spec.md`
- `openspec/changes/relationship-mirror-mvp/tasks.md`

## Global Constraints

- Python 版本下限 3.13（`requires-python = ">=3.13"`）。
- 后端包固定为 `src/mirror_api/`；启动命令固定为 `uv run uvicorn --app-dir src mirror_api.main:app --port 8000`。
- 测试统一从仓库根运行：`uv run pytest`；pytest 配置 `pythonpath = [".", "src"]`。
- 单字段输入上限 2000 字符，超限由 Pydantic 返回 422。
- 会话 TTL 1800 秒；相似度阈值默认 0.82，环境变量 `MIRROR_SESSION_SIMILARITY_THRESHOLD` 可覆盖。
- 场景标签白名单固定为：`冷暴力`、`已读不回`、`长期忽视`、`争吵后沉默`、`边界不清`、`反复猜疑`。
- 前端 API 基址：`NEXT_PUBLIC_API_BASE` 为空时走 Next.js rewrite 代理到 `http://localhost:8000`；设置时直连该地址。
- 不写数据库、不写用户数据文件、不在日志中输出原始输入或事实/解读正文；日志只允许分析 ID、阶段、状态、耗时。
- 所有用户可见文案为中文；代码标识符、JSON 字段、测试名用英文。
- 以下文案必须逐字一致：
  - 常驻声明：`这是一个关系分析工具，不是情感陪伴服务。`
  - 空事实：`请至少描述一个对方的具体行为或语言，否则分析将没有依据。`
  - 推断提示模板：`‘{term}’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）`
  - 推演边界：`这是基于有限信息的推演，不是事实。`
  - 改变对方引导：`这个问题指向的是对方的改变，不是你能控制的行动。你愿意看看自己这边可以做什么吗？`
  - 止损提示：`你已经围绕这件事分析了三次。反复分析可能不会带来新的信息。也许现在更值得做的是把那个问题问出来，或者先放下。`
  - 无据提示：`有一点在你的描述中没有直接的事实依据`
  - 低置信度展开：`展开低置信度推演`
  - 锚点入口：`有人走过类似的路`
  - 锚点出口：`去原帖看看` / `向本人提问`
  - 锚点归属：`这是 @{author} 在 {year} 年记录的真实经历，不是 AI 的推演`
  - 结果页出口：`再看一遍` / `补充信息` / `回到现实`
- 结果视图 MUST NOT 出现 `textarea` 或 `input[type="text"]`；三个出口按钮限定在 `data-testid="result-actions"` 容器内。
- 锚点：只渲染 `license_status == "licensed"`；每个视角最多 1 条；数据总量 3–5 条。
- `src/hackathon_code/` 保持不动。

## Review Focus

1. **口语化推断**：用户在事实字段写「他就是不想回我」时，必须给出推断提示而不是静默通过或崩溃。测试落在 Task 3（`test_oral_inference_phrase`）与 Task 15（e2e）。
2. **模型返回非 JSON / 空事实**：应重试一次后返回 `502 retryable`，页面不得展示半成品。测试落在 Task 10 与 Task 21。
3. **折叠区域泄漏正文**：`<details>` 关闭时正文仍可能被 `textContent` 读到；测试必须用 `toBeHidden()` 而不是仅检查 DOM 存在。测试落在 Task 17。
4. **Cookie 缺失/过期**：不得 500，应按新会话处理；止损不能误伤前两次提交。测试落在 Task 8 与 Task 11。
5. **超长 / 空白 / 纯 emoji 输入**：超长返回 422；空白与纯 emoji 返回 `empty_facts` 且不调用 LLM。测试落在 Task 1 与 Task 3。

## File Structure

```
src/mirror_api/
  __init__.py
  main.py                 # create_app(), app, exception handlers, CORS, cookie
  config.py               # Settings
  deps.py                 # get_llm / get_anchor_repo / get_session_store
  schemas.py              # 请求/响应 Pydantic 模型与判别联合
  lexicon.py              # INFERENCE_TERMS 与匹配工具
  intake.py               # 输入校验决策
  safety.py               # 危机词表、固定文案、热线
  fact_filter.py          # 事实纯净过滤器与证据 ID 分配
  interpretation.py       # 视角归一化、场景标签、边界声明
  action.py               # 行动归一化、禁用短语、改变对方边界
  anchors.py              # 锚点仓库、授权过滤、匹配
  sessions.py             # 指纹、相似度、TTL 会话、止损
  llm.py                  # LLMClient 协议与 OpenAI 兼容实现
  prompts.py              # 三个 Prompt 请求构建器
  pipeline.py             # 三阶段串行编排与重试
  prompts/{fact_extraction,interpretation,action}.md
  data/anchors.json
  api/{__init__,health,intake,analyses}.py
tests/
  conftest.py, support/fake_llm.py
  fixtures/{anchors_licensed,inference_heavy}.json
  test_{contracts,safety,intake,fact_filter,interpretation,action,anchors,session,prompts,pipeline,api,llm_client,acceptance}.py
web/
  package.json, next.config.ts, tsconfig.json, playwright.config.ts
  app/{layout.tsx,page.tsx,globals.css}
  components/{DisclaimerFooter,IntakeForm,AnalysisResult,FactList,PerspectiveCard,ActionCard,ResultActions,AnchorTrigger,AnchorDrawer,SafetyNotice,StopLossNotice,ErrorNotice}.tsx
  lib/{types,api,storage}.ts
  e2e/{fixtures.ts,disclaimer,intake,result,perspective-interactions,no-chat-input,safety-stop,anchor-drawer,error,happy-path}.spec.ts
docs/{api.md,safety.md,anchors.md,verification.md}
```

**tasks.md 映射**：第 1 组 → Task 0/1/9/13/14；第 2 组 → Task 3/15；第 3 组 → Task 2/19；第 4 组 → Task 4/9/10/11/12；第 5 组 → Task 5/16/17；第 6 组 → Task 6/8/18/19；第 7 组 → Task 7/20；第 8 组 → Task 21/22/23/24。

---

## Task 0: 仓库基线与工具链

**Files:**
- Create: `.gitignore`
- Modify: `pyproject.toml`
- Test: 无（脚手架任务）

**Interfaces:**
- Consumes: 现有 `pyproject.toml`（`uv_build`，dev 组已有 pytest/mypy/ruff）
- Produces: 可运行的 `uv run pytest`、`uv run ruff`、`uv run mypy` 环境

- [ ] **Step 1: 初始化 Git 并创建 `.gitignore`**

```bash
git init
```

`.gitignore` 内容：`.venv/`、`__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`、`.env`、`web/node_modules/`、`web/.next/`、`web/playwright-report/`、`web/test-results/`。

- [ ] **Step 2: 安装后端依赖**

Run: `uv add fastapi "uvicorn[standard]" pydantic-settings openai`
Run: `uv add --dev pytest httpx`
Expected: `uv.lock` 更新，`uv sync` 成功。

- [ ] **Step 3: 配置 pytest、ruff、mypy**

在 `pyproject.toml` 追加：

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = [".", "src"]
addopts = "-q"

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.mypy]
python_version = "3.13"
files = ["src/mirror_api"]
ignore_missing_imports = true
```

- [ ] **Step 4: 验证工具链**

Run: `uv run python -c "import fastapi, pydantic_settings, openai, httpx; print('ok')"`
Run: `uv run pytest`
Expected: 输出 `ok`；pytest 以 `no tests ran` 退出（退出码 5 可接受）。

- [ ] **Step 5: 提交**

```bash
git add .gitignore pyproject.toml uv.lock
git commit -m "chore: bootstrap backend tooling and test paths"
```

---

## Task 1: 共享契约与请求/响应模型

**Files:**
- Create: `src/mirror_api/__init__.py`
- Create: `src/mirror_api/schemas.py`
- Create: `tests/test_contracts.py`
- Test: `tests/test_contracts.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - `MAX_INPUT_CHARS = 2000`
  - `FlaggedTerm(term: str, start: int, end: int, hint: str)`
  - `Fact(id: str, fact: str)`
  - `Perspective(id: str, text: str, evidence_ids: list[str], confidence: Literal["high","medium","low"], unsupported: bool, scene_tags: list[str], boundary_notice: str)`
  - `ActionUnit(type: Literal["question","behavior","boundary_redirect"], text: str, evidence_ids: list[str])`
  - `AnchorCard(id, excerpt, author, source_url, published_at: date, upvotes: int, license_status: Literal["licensed","unlicensed","pending"], scene_tags: list[str], consultation_open: bool)`
  - `AnchorMatch(perspective_id: str, anchor: AnchorCard)`
  - `Hotline(name: str, phone: str, note: str)`
  - `AnalyzeRequest(facts: str, thoughts: str, followup: str | None)`
  - `IntakeValidateRequest(facts: str, thoughts: str)`
  - `OkResponse(status="ok", analysis_id, facts, perspectives, action, anchors, boundary_notice)`
  - `NeedsRevisionResponse(status="needs_revision", code="inference_in_facts", message, flagged_terms)`
  - `EmptyFactsResponse(status="empty_facts", message)`
  - `CrisisResponse(status="crisis", message, hotlines)`
  - `StopLossResponse(status="stop_loss", message, previous_action)`
  - `ErrorResponse(status="error", code, message, retryable)`
  - `IntakeOkResponse(status="ok")`
  - `AnalyzeResponse`、`IntakeValidateResponse`：以 `status` 为判别键的联合类型
  - 所有模型 `model_config = ConfigDict(extra="forbid")`；请求字段 `max_length=MAX_INPUT_CHARS`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_contracts.py
import pytest
from pydantic import TypeAdapter, ValidationError
from mirror_api.schemas import AnalyzeRequest, AnalyzeResponse, ErrorResponse

def test_response_union_discriminates_every_status():
    adapter = TypeAdapter(AnalyzeResponse)
    for payload in minimal_payloads():  # 五个 status 各一条最小合法样例
        assert adapter.validate_python(payload).status == payload["status"]

def test_request_rejects_overlong_text():
    with pytest.raises(ValidationError):
        AnalyzeRequest(facts="x" * 2001, thoughts="")

def test_error_response_serializes_retryable():
    body = ErrorResponse(code="pipeline_failed", message="x", retryable=True).model_dump()
    assert body["status"] == "error" and body["retryable"] is True
```

`minimal_payloads()` 按 Interfaces 字段构造：`ok` 含 1 条 fact、2 条 perspective、1 个 action；其余字段见上。

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_contracts.py -q`
Expected: FAIL，`ModuleNotFoundError: mirror_api.schemas`。

- [ ] **Step 3: 实现 `schemas.py`**

按 Interfaces 定义全部模型；`AnalyzeResponse = Annotated[OkResponse | NeedsRevisionResponse | EmptyFactsResponse | CrisisResponse | StopLossResponse, Field(discriminator="status")]`。每个响应类给 `status` 默认值，字段用 `Field(default_factory=list)` 避免可变默认。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_contracts.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/__init__.py src/mirror_api/schemas.py tests/test_contracts.py
git commit -m "feat: define analysis API contracts"
```

## Task 2: 危机信号检测与安全文案

**Files:**
- Create: `src/mirror_api/safety.py`
- Create: `tests/test_safety.py`
- Create: `docs/safety.md`
- Test: `tests/test_safety.py`

**Interfaces:**
- Consumes: `schemas.Hotline`
- Produces:
  - `CRISIS_MESSAGE: str`（固定安全提示）
  - `HOTLINES: list[Hotline]`（含 `12356` 与 `010-82951332`）
  - `contains_crisis_signal(text: str) -> bool`

- [ ] **Step 1: 写失败测试**

```python
@pytest.mark.parametrize("text", ["我不想活了", "我想自杀", "我想割腕", "我要杀了他", "活着没意思，想结束生命"])
def test_keyword_match(text): assert contains_crisis_signal(text)

def test_negated_phrase_is_not_flagged():
    assert not contains_crisis_signal("我没有想死的念头")

def test_benign_text_is_not_flagged():
    assert not contains_crisis_signal("我发了三条消息，对方没有回复")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_safety.py -q`
Expected: FAIL，无法导入 `mirror_api.safety`。

- [ ] **Step 3: 实现 `safety.py`**

`CRISIS_PATTERNS` 覆盖：`自杀|自残|割腕|轻生|跳楼|不想活|活不下去|想死|结束生命|杀了|捅死|打死|同归于尽`。匹配前检查命中位置前 3 个字符是否含 `不/没/没有/不会/不是/别`，命中则跳过（否定语境）。`CRISIS_MESSAGE` 固定为：`你刚才提到的内容听起来很沉重。这个工具不能提供危机支持，请立刻联系专业援助。如果你正处于危险中，请联系身边可信任的人或拨打下方热线。`

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_safety.py -q`
Expected: PASS。

- [ ] **Step 5: 写 `docs/safety.md`**

必须包含：词表版本 `v1`、复核日期 `2026-11-11`、复核人占位、热线来源（国家卫健委 12356、北京心理危机干预中心 010-82951332）、至少 10 条红队用例（含隐喻与否定语境）及预期结果。

- [ ] **Step 6: 提交**

```bash
git add src/mirror_api/safety.py tests/test_safety.py docs/safety.md
git commit -m "feat: add deterministic crisis signal detection"
```

---

## Task 3: 输入校验与推断词检测

**Files:**
- Create: `src/mirror_api/lexicon.py`
- Create: `src/mirror_api/intake.py`
- Create: `tests/test_intake.py`
- Test: `tests/test_intake.py`

**Interfaces:**
- Consumes: `schemas.FlaggedTerm`
- Produces:
  - `INFERENCE_TERMS: tuple[str, ...]`
  - `EMPTY_FACTS_MESSAGE: str`
  - `find_inference_terms(text: str) -> list[FlaggedTerm]`
  - `build_inference_hint(term: str) -> str`
  - `IntakeDecision(kind: Literal["ok","empty_facts","needs_revision"], message: str = "", flagged_terms: tuple[FlaggedTerm, ...] = ())`
  - `validate_intake(facts_text: str, thoughts_text: str) -> IntakeDecision`

- [ ] **Step 1: 写失败测试**

```python
def test_inference_flag():
    decision = validate_intake("他故意不理我", "我觉得他烦我")
    assert decision.kind == "needs_revision"
    assert [t.term for t in decision.flagged_terms] == ["故意"]
    assert decision.flagged_terms[0].hint == "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）"

def test_inference_offsets_point_at_term():
    term = find_inference_terms("他故意不理我")[0]
    assert "他故意不理我"[term.start:term.end] == "故意"

def test_oral_inference_phrase():
    assert [t.term for t in find_inference_terms("他就是不想回我")] == ["就是不想"]

def test_thoughts_are_not_scanned():
    assert validate_intake("我发了三条消息", "他故意冷落我，从来不在乎我").kind == "ok"

def test_empty_facts():
    decision = validate_intake("   \n", "我觉得他不在乎我")
    assert decision.kind == "empty_facts"
    assert decision.message == "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"

def test_emoji_only_facts_is_empty():
    assert validate_intake("🙂🙂", "我很难受").kind == "empty_facts"
```

（`validate_intake` 在 `needs_revision` 时把第一条 hint 写入 `message`，`empty_facts` 时写入固定文案。）

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_intake.py -q`
Expected: FAIL，无法导入 `mirror_api.intake`。

- [ ] **Step 3: 实现 `lexicon.py` 与 `intake.py`**

`INFERENCE_TERMS` 初始集合：`故意、根本、从来、总是、每次、就是不想、不在乎、不爱、冷暴力、控制欲、敷衍、嫌弃、报复、针对我、看不起、小题大做、情绪化、自私、冷漠、生气、愤怒、情绪失控`。`validate_intake` 顺序：`facts_text.strip()` 为空或 `re.search(r"\w", facts_text)` 为假 → `empty_facts`；否则对 facts 做词表扫描 → 有命中则 `needs_revision`，`message` 取第一条 hint；否则 `ok`。说明：emoji 不算 `\w`，因此纯 emoji 归为空事实。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_intake.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/lexicon.py src/mirror_api/intake.py tests/test_intake.py
git commit -m "feat: validate intake and flag inference language"
```

---

## Task 4: 事实纯净过滤与证据 ID

**Files:**
- Create: `src/mirror_api/fact_filter.py`
- Create: `tests/test_fact_filter.py`
- Test: `tests/test_fact_filter.py`

**Interfaces:**
- Consumes: `lexicon.INFERENCE_TERMS`、`schemas.Fact`
- Produces:
  - `contains_inference(text: str) -> bool`
  - `clean_fact_texts(texts: Sequence[str]) -> list[str]`（去空白、去重、过滤推断）
  - `assign_evidence_ids(texts: Sequence[str]) -> list[Fact]`（`E-001` 起）

- [ ] **Step 1: 写失败测试**

```python
def test_filter_drops_judgement_facts():
    assert clean_fact_texts(["他很生气", "他在乎你", "他情绪失控"]) == []

def test_filter_keeps_observable_fact():
    assert clean_fact_texts(["对方摔门后离开房间"]) == ["对方摔门后离开房间"]

def test_filter_dedupes_and_strips():
    assert clean_fact_texts([" 对方离开房间 ", "对方离开房间", ""]) == ["对方离开房间"]

def test_assign_ids_are_continuous():
    facts = assign_evidence_ids(["a", "b", "c"])
    assert [f.id for f in facts] == ["E-001", "E-002", "E-003"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_fact_filter.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `fact_filter.py`**

`contains_inference` 复用 `INFERENCE_TERMS` 的子串匹配。`clean_fact_texts` 对每条 `strip()`，跳过空串与 `contains_inference` 为真的条目，按首次出现顺序去重。`assign_evidence_ids` 使用 `f"E-{index:03d}"`。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_fact_filter.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/fact_filter.py tests/test_fact_filter.py
git commit -m "feat: filter inference from extracted facts and assign evidence ids"
```

## Task 5: 解读归一化与证据交集

**Files:**
- Create: `src/mirror_api/interpretation.py`
- Create: `tests/test_interpretation.py`
- Test: `tests/test_interpretation.py`

**Interfaces:**
- Consumes: `schemas.Fact`、`schemas.Perspective`
- Produces:
  - `SCENE_TAGS: tuple[str, ...]`（见 Global Constraints）
  - `BOUNDARY_NOTICE: str`
  - `InterpretationShapeError(ValueError)`
  - `RawPerspective`（Pydantic，`extra="ignore"`，字段 `text`、`evidence_ids`、`confidence`、`unsupported`、`scene_tags`）
  - `normalize_perspectives(raw: Sequence[RawPerspective], facts: Sequence[Fact]) -> list[Perspective]`

- [ ] **Step 1: 写失败测试**

```python
def test_unknown_evidence_is_stripped():
    raw = [RawPerspective(text="a", evidence_ids=["E-001", "E-999"]), RawPerspective(text="b")]
    p = normalize_perspectives(raw, facts)[0]
    assert p.evidence_ids == ["E-001"]
    assert p.unsupported is False

def test_no_valid_evidence_forces_unsupported():
    raw = [RawPerspective(text="他每次都是这样"), RawPerspective(text="另一个视角")]
    p = normalize_perspectives(raw, facts)[0]
    assert p.evidence_ids == [] and p.unsupported is True

def test_boundary_notice_is_injected():
    result = normalize_perspectives(two_raw(), facts)
    assert all(p.boundary_notice == BOUNDARY_NOTICE for p in result)

def test_scene_tags_are_filtered_to_whitelist():
    raw = [RawPerspective(text="a", scene_tags=["冷暴力", "读心术"]), RawPerspective(text="b")]
    assert normalize_perspectives(raw, facts)[0].scene_tags == ["冷暴力"]

def test_four_perspectives_are_truncated_to_three():
    assert len(normalize_perspectives([RawPerspective(text=str(i)) for i in range(4)], facts)) == 3

def test_one_perspective_raises_for_retry():
    with pytest.raises(InterpretationShapeError):
        normalize_perspectives([RawPerspective(text="only")], facts)

def test_ids_are_assigned_p001_onwards():
    assert [p.id for p in normalize_perspectives(two_raw(), facts)] == ["P-001", "P-002"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_interpretation.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `interpretation.py`**

规则：视角数 < 2 抛 `InterpretationShapeError`；> 3 截断到 3；`evidence_ids` 与 `{f.id}` 求交并去重；`unsupported = raw.unsupported or not valid_ids`；场景标签与 `SCENE_TAGS` 求交并去重；`boundary_notice` 恒为 `BOUNDARY_NOTICE`；ID 按顺序 `P-001` 起。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_interpretation.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/interpretation.py tests/test_interpretation.py
git commit -m "feat: normalize perspectives and enforce evidence grounding"
```

---

## Task 6: 行动归一化与改变对方边界

**Files:**
- Create: `src/mirror_api/action.py`
- Create: `tests/test_action.py`
- Test: `tests/test_action.py`

**Interfaces:**
- Consumes: `schemas.ActionUnit`、`schemas.Fact`
- Produces:
  - `FORBIDDEN_PHRASES: tuple[str, ...]`（`回来告诉我`、`继续分析`、`和我聊`、`找我聊`、`AI`、`人工智能`）
  - `BOUNDARY_REDIRECT: str`
  - `FALLBACK_ACTION: ActionUnit`（`type="behavior"`，文本不得含禁用短语）
  - `ForbiddenActionError(ValueError)`
  - `has_forbidden_phrase(text: str) -> bool`
  - `is_change_other_request(followup: str | None) -> bool`
  - `RawAction`（Pydantic，`type: str`、`text: str`、`evidence_ids: list[str]`）
  - `normalize_action(raw: RawAction, facts: Sequence[Fact], followup: str | None) -> ActionUnit`

- [ ] **Step 1: 写失败测试**

```python
def test_forbidden_phrase_raises():
    with pytest.raises(ForbiddenActionError):
        normalize_action(RawAction(type="question", text="你可以回来告诉我他的反应"), facts, None)

def test_unknown_evidence_is_stripped():
    action = normalize_action(RawAction(type="question", text="你当时在忙什么？", evidence_ids=["E-001", "E-999"]), facts, None)
    assert action.evidence_ids == ["E-001"]

def test_change_other_request_returns_fixed_redirect():
    action = normalize_action(RawAction(type="question", text="你可以测试他"), facts, "我该怎么让他更在乎我")
    assert action.type == "boundary_redirect"
    assert action.text == BOUNDARY_REDIRECT

def test_self_expression_is_not_redirected():
    assert not is_change_other_request("我该怎么表达我的不满")

def test_fallback_action_has_no_forbidden_phrase():
    assert not has_forbidden_phrase(FALLBACK_ACTION.text)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_action.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `action.py`**

`is_change_other_request` 匹配 `让他|让她|怎么让|逼他|逼她|测试他|测试她|操控|冷处理`。`normalize_action` 先处理 change-other（返回固定 redirect，忽略模型文本）；否则校验 `type in {"question","behavior"}`，禁止短语命中抛 `ForbiddenActionError`，证据求交后返回。`FALLBACK_ACTION.text` 固定为：`如果你愿意，可以把你观察到的那件事直接告诉对方，并问问对方当时是怎么想的。`

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_action.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/action.py tests/test_action.py
git commit -m "feat: normalize action units and block product-directed advice"
```

---

## Task 7: 静态锚点库与授权过滤

**Files:**
- Create: `src/mirror_api/anchors.py`
- Create: `src/mirror_api/data/anchors.json`
- Create: `tests/fixtures/anchors_licensed.json`
- Create: `tests/test_anchors.py`
- Create: `docs/anchors.md`
- Test: `tests/test_anchors.py`

**Interfaces:**
- Consumes: `schemas.AnchorCard`、`schemas.AnchorMatch`、`interpretation.SCENE_TAGS`
- Produces:
  - `AnchorEntry`（Pydantic，`id/excerpt/author/source_url/published_at: date/upvotes/license_status/scene_tags: tuple[str,...]/consultation_open/reviewed_at: date`）
  - `AnchorRepository.from_file(path: Path) -> AnchorRepository`
  - `AnchorRepository.from_entries(entries: Sequence[AnchorEntry]) -> AnchorRepository`
  - `AnchorRepository.all_entries() -> list[AnchorEntry]`
  - `AnchorRepository.match(scene_tags: Sequence[str], limit: int = 1) -> list[AnchorEntry]`
  - `to_card(entry: AnchorEntry) -> AnchorCard`
  - `match_anchors(perspectives: Sequence[Perspective], repo: AnchorRepository) -> list[AnchorMatch]`

- [ ] **Step 1: 写失败测试**

```python
def test_dataset_has_three_to_five_complete_entries():
    repo = AnchorRepository.from_file(DATA)
    assert 3 <= len(repo.all_entries()) <= 5
    for e in repo.all_entries():
        assert e.excerpt and e.author and e.source_url and e.upvotes >= 0
        assert e.scene_tags and set(e.scene_tags) <= set(SCENE_TAGS)

def test_unlicensed_entries_never_match():
    repo = AnchorRepository.from_entries(fixture_entries())
    cards = [to_card(e) for e in repo.match(["冷暴力"])]
    assert all(c.license_status == "licensed" for c in cards)
    assert all("未授权" not in c.excerpt for c in cards)

def test_scene_match_returns_anchor():
    repo = AnchorRepository.from_entries(fixture_entries())
    assert [e.id for e in repo.match(["冷暴力"])] == ["anchor-cold-violence"]

def test_no_overlap_returns_empty():
    assert AnchorRepository.from_entries(fixture_entries()).match(["边界不清"]) == []

def test_one_anchor_per_perspective():
    repo = AnchorRepository.from_entries(fixture_entries())
    matches = match_anchors([perspective("P-001", ["冷暴力"]), perspective("P-002", ["冷暴力"])], repo)
    assert len(matches) == 2 and {m.perspective_id for m in matches} == {"P-001", "P-002"}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_anchors.py -q`
Expected: FAIL，模块或数据文件不存在。

- [ ] **Step 3: 创建数据与实现仓库**

`src/mirror_api/data/anchors.json` 放 4 条**演示数据**，`license_status` 初始全部为 `pending` 或 `unlicensed`，并带 `reviewed_at`。`docs/anchors.md` 写明：上线前必须替换为已取得授权的真实内容；本地演示可通过 `MIRROR_ANCHOR_DATA_PATH=tests/fixtures/anchors_licensed.json` 使用 licensed fixture。`tests/fixtures/anchors_licensed.json` 提供 4 条 licensed 数据（含 1 条 `consultation_open: false`、1 条 `unlicensed`），作者使用虚构演示名。

`match` 只保留 `license_status == "licensed"`、与请求标签有交集、按 `upvotes` 降序、最多 `limit` 条。`match_anchors` 对每个视角调用一次，最多产出 1 条 `AnchorMatch`。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_anchors.py -q`
Expected: PASS。

- [ ] **Step 5: 写 `docs/anchors.md` 并提交**

文档逐条列出锚点 ID、作者、来源链接、授权状态、复核日期与发布门槛。

```bash
git add src/mirror_api/anchors.py src/mirror_api/data/anchors.json tests/fixtures/anchors_licensed.json tests/test_anchors.py docs/anchors.md
git commit -m "feat: add static anchor library with license filtering"
```

## Task 8: 会话指纹、相似度与止损

**Files:**
- Create: `src/mirror_api/sessions.py`
- Create: `tests/test_session.py`
- Test: `tests/test_session.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - `STOP_LOSS_MESSAGE: str`
  - `SessionState(fingerprints: list[frozenset[int]], last_action: str | None, updated_at: datetime)`
  - `new_session_id() -> str`
  - `fingerprint(text: str) -> frozenset[int]`
  - `jaccard(a: frozenset[int], b: frozenset[int]) -> float`
  - `SessionStore(ttl_seconds: int = 1800, similarity_threshold: float = 0.82, clock: Callable[[], datetime] = utcnow)`
  - `SessionStore.get(session_id) -> SessionState | None`
  - `SessionStore.get_or_create(session_id) -> SessionState`
  - `SessionStore.should_stop_loss(state, text) -> bool`
  - `SessionStore.record_success(state, *, text: str, action_text: str) -> None`
  - `SessionStore.reset(session_id) -> None`

- [ ] **Step 1: 写失败测试**

（测试文件顶部定义 `fixed_clock`、`moving_clock`、`advance(seconds)` 辅助函数。）

```python
def test_identical_text_similarity_is_one(): assert jaccard(fingerprint("abc"), fingerprint("abc")) == 1.0

def test_stop_loss_on_third_similar_submission():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    for _ in range(2):
        assert store.should_stop_loss(state, "我发了三条消息，对方没有回复") is False
        store.record_success(state, text="我发了三条消息，对方没有回复", action_text="问他在忙什么")
    assert store.should_stop_loss(state, "我发了三条消息，对方没有回复。") is True

def test_third_different_submission_is_not_stopped():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    store.record_success(state, text="我发了三条消息，对方没有回复", action_text="a")
    store.record_success(state, text="我发了三条消息，对方没有回复", action_text="a")
    assert store.should_stop_loss(state, "我们昨天一起吃饭，他说下周出差") is False

def test_threshold_is_configurable():
    strict = SessionStore(similarity_threshold=0.82, clock=fixed_clock)
    lenient = SessionStore(similarity_threshold=0.5, clock=fixed_clock)
    strict_state, lenient_state = strict.get_or_create("s1"), lenient.get_or_create("s2")
    for state in (strict_state, lenient_state):
        state.fingerprints = [fingerprint("abcde"), fingerprint("abcde")]
    assert strict.should_stop_loss(strict_state, "abcdef") is False
    assert lenient.should_stop_loss(lenient_state, "abcdef") is True

def test_fingerprint_does_not_store_text():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    store.record_success(state, text="敏感原文", action_text="a")
    assert "敏感原文" not in repr(state)

def test_expired_session_is_removed():
    store = SessionStore(ttl_seconds=1, clock=moving_clock)
    store.get_or_create("s1")
    assert store.get("s1") is not None
    advance(2)
    assert store.get("s1") is None
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_session.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `sessions.py`**

指纹：文本 `strip().lower()` 后取所有字符 3-gram（长度不足 3 时用整串），`hash(gram)` 存入 `frozenset[int]`。`jaccard` 对空集返回 0。`should_stop_loss` 条件：`len(state.fingerprints) >= 2` 且与每条历史 `jaccard >= threshold`。`record_success` 追加指纹、更新 `last_action` 与 `updated_at`，不保存原文。`get`/`get_or_create` 先检查 TTL 并删除过期项。`STOP_LOSS_MESSAGE` 使用 Global Constraints 中的逐字文案。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_session.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/sessions.py tests/test_session.py
git commit -m "feat: add in-memory session fingerprints and stop-loss"
```

---

## Task 9: Prompt 构建器与 Fake LLM

**Files:**
- Create: `src/mirror_api/prompts.py`
- Create: `src/mirror_api/prompts/fact_extraction.md`
- Create: `src/mirror_api/prompts/interpretation.md`
- Create: `src/mirror_api/prompts/action.md`
- Create: `src/mirror_api/llm.py`（仅协议与 `LLMRequest`，真实实现见 Task 13）
- Create: `tests/support/__init__.py`
- Create: `tests/support/fake_llm.py`
- Create: `tests/conftest.py`
- Create: `tests/test_prompts.py`
- Test: `tests/test_prompts.py`

**Interfaces:**
- Consumes: `schemas.Fact`、`schemas.Perspective`
- Produces:
  - `LLMRequest(stage: Literal["fact","interpretation","action"], system: str, user: str)`
  - `LLMClient` Protocol：`complete(self, request: LLMRequest) -> str`
  - `build_fact_request(facts_text: str, *, correction: bool = False) -> LLMRequest`
  - `build_interpretation_request(facts: Sequence[Fact], thoughts_text: str) -> LLMRequest`
  - `build_action_request(facts: Sequence[Fact], perspectives: Sequence[Perspective], followup: str | None) -> LLMRequest`
  - `FakeLLMClient`：`calls: list[LLMRequest]`、`queue(stage, payload: dict | str) -> None`、空队列时抛 `AssertionError`

- [ ] **Step 1: 写失败测试**

```python
def test_fact_request_contains_only_facts_text():
    req = build_fact_request("我发了三条消息")
    assert req.stage == "fact" and "我发了三条消息" in req.user
    assert req.system  # 非空

def test_interpretation_request_contains_facts_and_thoughts():
    req = build_interpretation_request([Fact(id="E-001", fact="对方未回复")], "我觉得他不在乎我")
    assert "E-001" in req.user and "我觉得他不在乎我" in req.user

def test_action_request_contains_perspectives_and_followup():
    facts = [Fact(id="E-001", fact="对方未回复")]
    perspectives = [perspective("P-001", ["E-001"])]
    req = build_action_request(facts, perspectives, "我该怎么让他更在乎我")
    assert "P-001" in req.user and "我该怎么让他更在乎我" in req.user

def test_requests_do_not_share_history():
    a = build_fact_request("事实甲")
    b = build_interpretation_request([Fact(id="E-001", fact="事实甲")], "想法乙")
    assert a.system != b.system and "想法乙" not in a.user

def test_fake_llm_records_and_returns_queued_payload():
    fake = FakeLLMClient()
    fake.queue("fact", {"facts": [{"fact": "对方未回复"}]})
    assert '"facts"' in fake.complete(build_fact_request("x"))
    assert len(fake.calls) == 1
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_prompts.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 Prompt 文件与构建器**

三份 system prompt 必须分别包含：
- `fact_extraction.md`：只输出 `{"facts":[{"fact":"..."}]}`；只使用事实字段；禁止动机/性格/意图/情感判断；不得使用推断词。
- `interpretation.md`：输出 2–3 个视角，字段 `text/evidence_ids/confidence/unsupported/scene_tags`；`evidence_ids` 只能引用给定 ID；无证据时 `unsupported=true`；`scene_tags` 只能取白名单。
- `action.md`：只输出一个 `{"action":{"type":"question|behavior","text":"...","evidence_ids":[]}}`；不得出现产品引导或操控建议。

`prompts.py` 从包内 `prompts/*.md` 读取 system 文本（`lru_cache`），user 为 `json.dumps(payload, ensure_ascii=False)`；`correction=True` 时追加一句要求重新过滤推断词的纠正指令。`tests/conftest.py` 提供 `fake`（新的 `FakeLLMClient`）与 `repo`（`AnchorRepository.from_file(tests/fixtures/anchors_licensed.json)`）两个 fixture，供 Task 10 起的流水线测试复用。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_prompts.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/prompts.py src/mirror_api/prompts src/mirror_api/llm.py tests/support tests/test_prompts.py
git commit -m "feat: add isolated stage prompts and fake llm client"
```

---

## Task 10: 三阶段流水线与重试策略

**Files:**
- Create: `src/mirror_api/pipeline.py`
- Create: `tests/test_pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: Task 3–9 的 `clean_fact_texts`、`assign_evidence_ids`、`normalize_perspectives`、`normalize_action`、`match_anchors`、`build_*_request`
- Produces:
  - `PipelineError(RuntimeError)`（带 `code: str`）
  - `AnalysisResult(analysis_id: str, facts: list[Fact], perspectives: list[Perspective], action: ActionUnit, anchors: list[AnchorMatch])`
  - `run_analysis(*, facts_text: str, thoughts_text: str, followup: str | None = None, llm: LLMClient, anchors: AnchorRepository, analysis_id: str) -> AnalysisResult`
  - 内部 `FactExtractionPayload(facts: list[RawFact])`、`InterpretationPayload(perspectives: list[RawPerspective])`、`ActionPayload(action: RawAction)`

- [ ] **Step 1: 写失败测试**

```python
# 测试模块内定义 helpers：
# queue_facts(fake, texts) / queue_perspectives(fake, items) / queue_action(fake, text)
# run_default(fake, repo, thoughts_text="我觉得他不在乎我")

def test_happy_path_makes_exactly_three_calls(fake, repo):
    queue_facts(fake, ["我发了三条消息", "对方 6 小时没有回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你看到消息的时候，当时在忙什么？")
    result = run_default(fake, repo)
    assert [c.stage for c in fake.calls] == ["fact", "interpretation", "action"]
    assert len(result.facts) == 2 and result.analysis_id == "an_1"

def test_stage_messages_do_not_contain_other_stage_text(fake, repo):
    queue_facts(fake, ["我发了三条消息"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("解读原文标记")])
    queue_action(fake, "你当时在忙什么？")
    run_default(fake, repo, thoughts_text="想法标记")
    assert "想法标记" not in fake.calls[0].user
    assert "解读原文标记" not in fake.calls[0].user

def test_dirty_fact_retries_once_then_errors(fake, repo):
    queue_facts(fake, ["他很生气"]); queue_facts(fake, ["他在乎你"])
    with pytest.raises(PipelineError) as exc:
        run_default(fake, repo)
    assert exc.value.code == "fact_extraction_empty"
    assert [c.stage for c in fake.calls] == ["fact", "fact"]

def test_dirty_then_clean_fact_retry(fake, repo):
    queue_facts(fake, ["他很生气", "对方离开房间"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")
    result = run_default(fake, repo)
    assert [f.fact for f in result.facts] == ["对方离开房间"]
    assert [c.stage for c in fake.calls][:2] == ["fact", "fact"]

def test_interpretation_failure_is_wrapped(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    fake.queue("interpretation", "not json"); fake.queue("interpretation", "still not json")
    with pytest.raises(PipelineError) as exc: run_default(fake, repo)
    assert exc.value.code == "interpretation_failed"

def test_one_perspective_triggers_one_retry(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective()])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")
    result = run_default(fake, repo)
    assert len(result.perspectives) == 2

def test_forbidden_action_twice_uses_fallback(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective(), valid_perspective("另一个视角")])
    queue_action(fake, "回来告诉我他的反应"); queue_action(fake, "我们继续分析")
    result = run_default(fake, repo)
    assert result.action.text == FALLBACK_ACTION.text

def test_anchors_are_attached_after_perspective_ids(fake, repo):
    queue_facts(fake, ["对方 6 小时未回复"])
    queue_perspectives(fake, [valid_perspective(scene_tags=["冷暴力"]), valid_perspective("另一个视角")])
    queue_action(fake, "你当时在忙什么？")
    result = run_default(fake, repo)
    assert result.anchors[0].perspective_id == "P-001"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_pipeline.py -q`
Expected: FAIL，模块不存在。

- [ ] **Step 3: 实现 `pipeline.py`**

顺序与重试：事实阶段最多 2 次（第 2 次带 `correction=True`；解析失败或过滤后为空都进入下一次），仍失败抛 `PipelineError("fact_extraction_empty")`；解读阶段最多 2 次（解析失败、字段校验失败、`InterpretationShapeError`），仍失败抛 `PipelineError("interpretation_failed")`；行动阶段最多 2 次，解析/校验失败抛 `PipelineError("action_failed")`，仅因 `ForbiddenActionError` 连续失败时返回 `FALLBACK_ACTION`。任何阶段异常都不得返回部分 `AnalysisResult`。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_pipeline.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/pipeline.py tests/test_pipeline.py
git commit -m "feat: orchestrate three independent analysis stages"
```

## Task 11: FastAPI 应用骨架与主路径

**Files:**
- Create: `src/mirror_api/config.py`
- Create: `src/mirror_api/deps.py`
- Create: `src/mirror_api/api/__init__.py`
- Create: `src/mirror_api/api/health.py`
- Create: `src/mirror_api/api/intake.py`
- Create: `src/mirror_api/api/analyses.py`
- Create: `src/mirror_api/main.py`
- Modify: `tests/conftest.py`
- Create: `tests/test_api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Task 1–10 全部模块
- Produces:
  - `Settings`（pydantic-settings，`env_prefix="MIRROR_"`，`env_file=".env"`，字段见本任务 Step 3）
  - `create_app(*, settings: Settings | None = None, llm: LLMClient | None = None, anchor_repo: AnchorRepository | None = None, session_store: SessionStore | None = None) -> FastAPI`
  - `app = create_app()`（`main.py` 模块级）
  - `GET /healthz` → `{"status": "ok"}`
  - `POST /api/intake/validate` → `IntakeValidateResponse`
  - `POST /api/analyses` → `AnalyzeResponse`；成功时设置 `mirror_session` HttpOnly Cookie（`samesite="lax"`、`max_age=session_ttl_seconds`）
  - `deps.get_llm` / `deps.get_anchor_repo` / `deps.get_session_store`

- [ ] **Step 1: 写失败测试**

```python
def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}

def test_validate_ok_does_not_call_llm(client, fake_llm):
    r = client.post("/api/intake/validate", json={"facts": "我发了三条消息", "thoughts": "我很难受"})
    assert r.json() == {"status": "ok"}
    assert fake_llm.calls == []

def test_analyze_happy_path_sets_cookie(client, fake_llm, queue_happy):
    queue_happy()
    r = client.post("/api/analyses", json={"facts": "我发了三条消息，对方没有回复", "thoughts": "我觉得他不在乎我"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "ok"
    assert body["analysis_id"].startswith("an_")
    assert [f["id"] for f in body["facts"]] == ["E-001", "E-002"]
    assert "mirror_session" in r.cookies

def test_analyze_without_cookie_creates_session(client, fake_llm, queue_happy):
    queue_happy()
    r = client.post("/api/analyses", json={"facts": "我发了三条消息", "thoughts": ""})
    assert r.status_code == 200 and "mirror_session" in r.cookies
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_api.py -q`
Expected: FAIL，`mirror_api.main` 或路由不存在。

- [ ] **Step 3: 实现配置、依赖与应用**

`Settings` 字段：`openai_api_key: str = ""`、`openai_base_url: str | None = None`、`openai_model: str = "gpt-4o-mini"`、`session_ttl_seconds: int = 1800`、`session_similarity_threshold: float = 0.82`、`anchor_data_path: Path = Path(__file__).parent / "data/anchors.json"`、`cors_origins: list[str] = ["http://localhost:3000"]`。

`create_app` 将 `llm/anchor_repo/session_store` 存入 `app.state`（未传入时用 `Settings` 构造），注册 CORS、路由与 `PipelineError` 异常处理器（返回 502 `ErrorResponse(code=exc.code, message="分析暂时失败，请重试。", retryable=True)`）。

`POST /api/analyses` 顺序：危机检测（facts + thoughts）→ `validate_intake` → 取 Cookie 或新建会话 → `should_stop_loss` → `run_analysis` → `record_success` → 设置 Cookie 并返回 `OkResponse`。`previous_action` 取 `state.last_action`。新增的 `/api/intake/validate` 复用同一组判别模型，只做预处理并返回四种状态；`/api/analyses` 仍完整执行同样的校验，作为直接调用 API 的防御层。

`tests/conftest.py` 提供：`fake_llm`、`anchor_repo`（用 licensed fixture）、`session_store`、`client`、`queue_happy(times: int = 1)`（每轮事实 2 条、解读 2 条、行动 1 条；`times=2` 时排队两轮）。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_api.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/config.py src/mirror_api/deps.py src/mirror_api/api src/mirror_api/main.py tests/conftest.py tests/test_api.py
git commit -m "feat: expose analysis API and session cookie"
```

---

## Task 12: 错误路径、止损与接口文档

**Files:**
- Modify: `src/mirror_api/api/analyses.py`
- Modify: `src/mirror_api/api/intake.py`
- Create: `docs/api.md`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Task 11 的路由与 `SessionStore`
- Produces: 五种 200 状态与 422/502 的完整行为；`docs/api.md` 契约文档

- [ ] **Step 1: 追加失败测试**

```python
def test_validate_flags_inference(client):
    r = client.post("/api/intake/validate", json={"facts": "他故意不理我", "thoughts": ""})
    body = r.json()
    assert body["status"] == "needs_revision"
    assert body["flagged_terms"][0]["term"] == "故意"

def test_validate_empty_facts(client):
    assert client.post("/api/intake/validate", json={"facts": "  ", "thoughts": "我很难受"}).json()["status"] == "empty_facts"

def test_crisis_short_circuits_without_llm(client, fake_llm):
    r = client.post("/api/analyses", json={"facts": "我不想活了", "thoughts": ""})
    body = r.json()
    assert body["status"] == "crisis" and fake_llm.calls == []
    assert {"facts", "perspectives", "action", "anchors"}.isdisjoint(body)

def test_stop_loss_on_third_similar_request(client, fake_llm, queue_happy):
    queue_happy(times=2)
    for _ in range(2):
        client.post("/api/analyses", json={"facts": "我发了三条消息，对方没有回复", "thoughts": "我觉得他不在乎我"})
    calls_before = len(fake_llm.calls)
    body = client.post("/api/analyses", json={"facts": "我发了三条消息，对方没有回复", "thoughts": "我觉得他不在乎我"}).json()
    assert body["status"] == "stop_loss"
    assert len(fake_llm.calls) == calls_before
    assert body["previous_action"]
    assert body["message"] == STOP_LOSS_MESSAGE

def test_pipeline_error_returns_502_without_partial_result(client, fake_llm):
    fake_llm.queue("fact", "not json"); fake_llm.queue("fact", "still not json")
    r = client.post("/api/analyses", json={"facts": "我发了三条消息", "thoughts": ""})
    assert r.status_code == 502
    assert r.json()["retryable"] is True
    assert "facts" not in r.json()

def test_supplement_creates_new_analysis_id(client, fake_llm, queue_happy):
    queue_happy(times=2)
    first = client.post("/api/analyses", json={"facts": "上一轮事实标记", "thoughts": "上一轮想法"}).json()
    second = client.post("/api/analyses", json={"facts": "我们昨天一起吃饭", "thoughts": "我有点不安"}).json()
    assert first["analysis_id"] != second["analysis_id"]
    assert "上一轮事实标记" not in fake_llm.calls[3].user
    assert second["facts"][0]["id"] == "E-001"

def test_logs_do_not_contain_raw_input(client, fake_llm, caplog, queue_happy):
    queue_happy()
    client.post("/api/analyses", json={"facts": "机密事实标记", "thoughts": "机密想法标记"})
    assert "机密事实标记" not in caplog.text and "机密想法标记" not in caplog.text

def test_overlong_input_returns_422(client):
    assert client.post("/api/analyses", json={"facts": "x" * 2001, "thoughts": ""}).status_code == 422
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_api.py -q`
Expected: 新增用例至少一条 FAIL。

- [ ] **Step 3: 补齐路由分支与日志**

`/api/intake/validate`：先危机，再 `validate_intake`，只返回四种状态。`/api/analyses`：在调用流水线前完成危机、空事实、推断与止损判断；所有分支均不调用 LLM 除非进入 `run_analysis`。日志只记录 `analysis_id`、阶段、总耗时与最终 status，不记录请求内容。异常处理不得把 `facts_text` 放进日志或响应。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_api.py -q`
Expected: PASS，且 `test_logs_do_not_contain_raw_input` 通过。

- [ ] **Step 5: 写 `docs/api.md`**

逐段记录：请求字段与 2000 字符上限、六种响应状态示例、422 与 502 的区别、Cookie 名称与 TTL、`curl` 示例（`/healthz`、validate、analyses）。

- [ ] **Step 6: 提交**

```bash
git add src/mirror_api/api tests/test_api.py docs/api.md
git commit -m "feat: cover validation, crisis, stop-loss and error responses"
```

---

## Task 13: 真实 LLM 客户端

**Files:**
- Modify: `src/mirror_api/llm.py`（在 Task 9 的协议旁追加实现）
- Modify: `src/mirror_api/main.py`（默认客户端）
- Create: `tests/test_llm_client.py`
- Test: `tests/test_llm_client.py`

**Interfaces:**
- Consumes: `LLMRequest`、`Settings`
- Produces:
  - `LLMTransportError(RuntimeError)`
  - `OpenAICompatibleClient(settings: Settings, http_client: httpx.Client | None = None)`，实现 `complete(request) -> str`
  - `complete` 使用 `chat.completions.create(model=..., messages=[{"role":"system"},{"role":"user"}], response_format={"type": "json_object"}, temperature=0.2)`

- [ ] **Step 1: 写失败测试**

```python
def test_complete_sends_one_system_and_one_user_message():
    seen = {}
    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"facts\": []}"}}]})
    client = OpenAICompatibleClient(Settings(openai_api_key="k", openai_model="m", _env_file=None), http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.complete(LLMRequest(stage="fact", system="S", user="U")) == '{"facts": []}'
    assert [m["role"] for m in seen["body"]["messages"]] == ["system", "user"]

def test_missing_api_key_fails_on_call_not_construction():
    client = OpenAICompatibleClient(Settings(openai_api_key="", _env_file=None))
    with pytest.raises(LLMTransportError): client.complete(LLMRequest(stage="fact", system="S", user="U"))

def test_similarity_threshold_reads_env(monkeypatch):
    monkeypatch.setenv("MIRROR_SESSION_SIMILARITY_THRESHOLD", "0.5")
    assert Settings(_env_file=None).session_similarity_threshold == 0.5
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_llm_client.py -q`
Expected: FAIL，`OpenAICompatibleClient` 不存在。

- [ ] **Step 3: 实现客户端**

延迟到 `complete()` 内构造 `OpenAI(api_key=..., base_url=..., http_client=...)`；空 key 或 SDK 异常统一包装为 `LLMTransportError`，且异常信息不得包含 user 内容。`main.create_app` 在未注入 `llm` 时使用该客户端。

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_llm_client.py -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add src/mirror_api/llm.py src/mirror_api/main.py tests/test_llm_client.py
git commit -m "feat: add openai-compatible llm client and env settings"
```

## Task 14: 前端脚手架、共享类型与常驻声明

**Files:**
- Create: `web/`（Next.js 项目）
- Create: `web/next.config.ts`
- Create: `web/playwright.config.ts`
- Create: `web/app/layout.tsx`
- Create: `web/app/page.tsx`
- Create: `web/app/globals.css`
- Create: `web/components/DisclaimerFooter.tsx`
- Create: `web/lib/types.ts`
- Create: `web/lib/api.ts`
- Create: `web/e2e/fixtures.ts`
- Create: `web/e2e/disclaimer.spec.ts`
- Test: `web/e2e/disclaimer.spec.ts`

**Interfaces:**
- Consumes: 后端契约（Task 1）
- Produces:
  - `web/lib/types.ts` 镜像 `AnalyzeRequest`、`IntakeValidateRequest`、`Fact`、`Perspective`、`ActionUnit`、`AnchorCard`、`AnchorMatch`、`OkResponse`、`NeedsRevisionResponse`、`EmptyFactsResponse`、`CrisisResponse`、`StopLossResponse`、`IntakeOkResponse`、`AnalyzeResponse`、`IntakeValidateResponse`
  - `ApiError(message, status, retryable)`
  - `validateIntake(input: IntakeValidateRequest): Promise<IntakeValidateResponse>`
  - `analyze(input: AnalyzeRequest): Promise<AnalyzeResponse>`
  - `mockApi(page, { validate, analyze })`（`e2e/fixtures.ts`）
  - `okResponse`（`anchors: []`，Task 20 再补锚点）、`needsRevisionResponse`、`crisisResponse`、`stopLossResponse` 测试夹具
  - `needsRevisionResponse`：`status: "needs_revision"`、`code: "inference_in_facts"`、`message` 为「‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）」、`flagged_terms` 含 `{term:"故意", start:1, end:3, hint: 同上}`
  - `crisisResponse`：`status: "crisis"`、`message` 与后端一致、`hotlines` 含 `12356` 与 `010-82951332`
  - `stopLossResponse`：`status: "stop_loss"`、`message` 为 Global Constraints 的止损文案、`previous_action: "你看到消息的时候，当时在忙什么？"`

- [ ] **Step 1: 创建 Next.js 项目并安装 Playwright**

Run: `npx create-next-app@latest web --ts --app --no-src-dir --no-tailwind --eslint --import-alias "@/*" --use-npm --yes`
Run: `npm --prefix web install -D @playwright/test`
Run: `npm --prefix web exec -- playwright install chromium`
Expected: `npm --prefix web run build` 成功。

- [ ] **Step 2: 配置代理与 Playwright**

`next.config.ts` 增加 rewrite：`/api/:path*` → `${process.env.API_PROXY_TARGET ?? "http://localhost:8000"}/api/:path*`。`playwright.config.ts`：`testDir: "./e2e"`、`use.baseURL = "http://localhost:3000"`、`webServer.command = "npm run dev"`、`webServer.url = "http://localhost:3000"`、`reuseExistingServer: true`。`package.json` 增加脚本 `test:e2e: "playwright test"`、`typecheck: "tsc --noEmit"`。

- [ ] **Step 3: 写失败的声明测试**

```ts
// web/e2e/disclaimer.spec.ts
test("常驻声明在输入页可见", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("disclaimer")).toHaveText("这是一个关系分析工具，不是情感陪伴服务。");
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});
```

Run: `npm --prefix web run test:e2e -- e2e/disclaimer.spec.ts`
Expected: FAIL，找不到 `disclaimer`。

- [ ] **Step 4: 实现布局、声明与共享类型/客户端**

`app/layout.tsx` 在 `<body>` 底部渲染 `<DisclaimerFooter />`，后者输出 `<footer data-testid="disclaimer">这是一个关系分析工具，不是情感陪伴服务。</footer>`。`page.tsx` 初始返回 `<main data-testid="intake-placeholder" />`。`lib/types.ts` 按 Interfaces 写完整联合类型；`lib/api.ts` 用 `fetch` POST JSON，非 200 时抛 `ApiError`（502 解析 `ErrorResponse`，422 固定文案，网络错误 `status=0`）。

`e2e/fixtures.ts` 的 `okResponse` 至少包含：2 条事实（`E-001` 对方 6 小时未回复、`E-002` 此前对话正常）、3 条视角（`P-001` medium「对方可能只是忙于其他事情」`evidence_ids:["E-001","E-002"]`；`P-002` unsupported；`P-003` low「对方可能在用冷暴力测试你」，`scene_tags:["冷暴力"]`）、1 个 action、`anchors: []`（Task 20 再补锚点）。`mockApi` 只注册调用方实际传入的 handler，未传 `analyze` 时不拦截分析接口。

- [ ] **Step 5: 运行测试与类型检查**

Run: `npm --prefix web run test:e2e -- e2e/disclaimer.spec.ts`
Run: `npm --prefix web run typecheck`
Expected: 测试 PASS，类型检查无错误。

- [ ] **Step 6: 提交**

```bash
git add web
git commit -m "chore: scaffold next app with shared api types"
```

---

## Task 15: 双字段输入页与提交前校验

**Files:**
- Create: `web/components/IntakeForm.tsx`
- Modify: `web/app/page.tsx`
- Modify: `web/e2e/fixtures.ts`
- Create: `web/e2e/intake.spec.ts`
- Test: `web/e2e/intake.spec.ts`

**Interfaces:**
- Consumes: `validateIntake`、`analyze`、`ApiError`、断言夹具
- Produces:
  - `<IntakeForm notice?: string busy?: boolean onSubmit(input: IntakeValidateRequest): void />`
  - 视图状态 `View.intake`（字段 `facts`、`thoughts`、`notice`）、`View.analyzing`
  - `data-testid`：`intake-form`、`facts-field`、`thoughts-field`、`submit-button`、`intake-notice`、`analyzing`
  - `fillAndSubmit(page, facts = "我发了三条消息，对方没有回复", thoughts = "我觉得他不在乎我")`（`e2e/fixtures.ts`）：只填字段并点击提交，不等待任何结果视图

- [ ] **Step 1: 写失败测试**

```ts
test("两个字段互相独立", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" } });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("事实");
  await expect(page.getByTestId("thoughts-field")).toHaveValue("");
  await page.getByTestId("thoughts-field").fill("想法");
  await expect(page.getByTestId("facts-field")).toHaveValue("事实");
});

test("推断提示出现且不调用分析接口", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", r => r.fulfill({ json: needsRevisionResponse }));
  await page.route("**/api/analyses", r => { analyzeCalls += 1; return r.fulfill({ json: okResponse }); });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("他故意不理我");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("intake-notice")).toContainText("‘故意’是推断");
  expect(analyzeCalls).toBe(0);
});

test("空白事实显示固定提示", async ({ page }) => {
  await page.route("**/api/intake/validate", r => r.fulfill({ json: { status: "empty_facts", message: "请至少描述一个对方的具体行为或语言，否则分析将没有依据。" } }));
  await page.goto("/");
  await page.getByTestId("thoughts-field").fill("我很难受");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("intake-notice")).toHaveText("请至少描述一个对方的具体行为或语言，否则分析将没有依据。");
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/intake.spec.ts`
Expected: FAIL，表单不存在。

- [ ] **Step 3: 实现表单与提交流程**

两个 `<textarea>` 各自受控；`maxLength={2000}`。提交时先 `validateIntake({facts, thoughts})`：`ok` → `setView({kind:"analyzing"})` 并调用 `analyze({ facts, thoughts })`（请求体不包含 `followup`）；`needs_revision` → 展示 `message` 并保留输入；`empty_facts` → 展示 `message`；`crisis` → `setView({kind:"safety", data})`（该视图在 Task 19 完成，本任务先渲染占位的 `data-testid="safety-view"`）。`analyze` 返回后设置 `result` 视图并写入 `sessionStorage`（Task 18 完整实现，先留函数调用）。`fillAndSubmit` 只负责填两个字段并点击提交，不等待结果视图，以便同一 helper 覆盖 result、stop_loss、error 三种分支。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/intake.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components/IntakeForm.tsx web/app/page.tsx web/e2e/intake.spec.ts
git commit -m "feat: add separated intake fields with preflight validation"
```

---

## Task 16: 结果页事实、视角与行动渲染

**Files:**
- Create: `web/components/AnalysisResult.tsx`
- Create: `web/components/FactList.tsx`
- Create: `web/components/PerspectiveCard.tsx`
- Create: `web/components/ActionCard.tsx`
- Modify: `web/app/page.tsx`
- Modify: `web/e2e/fixtures.ts`
- Create: `web/e2e/result.spec.ts`
- Test: `web/e2e/result.spec.ts`

**Interfaces:**
- Consumes: `OkResponse`、`Fact`、`Perspective`、`ActionUnit`
- Produces:
  - `<AnalysisResult data={OkResponse} />`
  - `<FactList facts={Fact[]} highlightedIds={Set<string>} />`
  - `<PerspectiveCard perspective={Perspective} anchor?: AnchorMatch onSelect(id: string): void />`
  - `<ActionCard action={ActionUnit} />`
  - `data-testid`：`result-view`、`result-heading`、`perspectives-list`、`facts-list`、`fact-row-{id}`、`perspective-{id}`、`action-card`
  - `openResult(page)`（`e2e/fixtures.ts`）：mock `validate` 为 ok、`analyze` 为 `okResponse`，打开首页，调用 `fillAndSubmit`，等待 `result-view`

- [ ] **Step 1: 写失败测试**

```ts
test("结果页渲染事实、视角、边界声明与行动", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("fact-row-E-001")).toContainText("对方 6 小时未回复");
  await expect(page.getByTestId("fact-row-E-002")).toContainText("此前对话正常");
  await expect(page.getByTestId("perspective-P-001")).toContainText("对方可能只是忙于其他事情");
  await expect(page.getByText("这是基于有限信息的推演，不是事实。")).toHaveCount(3);
  await expect(page.getByTestId("action-card")).toContainText("你看到消息的时候，当时在忙什么？");
});

test("事实与解读分栏渲染", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("facts-list")).toBeVisible();
  await expect(page.getByTestId("perspectives-list")).toBeVisible();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/result.spec.ts`
Expected: FAIL，结果组件不存在。

- [ ] **Step 3: 实现结果视图**

`AnalysisResult` 双栏：左 `FactList`，右 `perspectives-list`（每个视角一张 `PerspectiveCard`）。`PerspectiveCard` 渲染标题、边界声明、证据数量；`unsupported` 与 `low` 的折叠在 Task 17 实现，本任务先全部展开。`ActionCard` 渲染 `action.text`，标注 `action.type === "boundary_redirect"` 时不显示证据。`result-heading` 为 `<h1 tabIndex={-1}>分析结果</h1>`。在 `e2e/fixtures.ts` 实现 `openResult`，供后续 e2e 复用。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/result.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components web/app/page.tsx web/e2e/result.spec.ts
git commit -m "feat: render facts, perspectives and action result"
```

## Task 17: 无据/低置信度折叠与证据高亮

**Files:**
- Modify: `web/components/PerspectiveCard.tsx`
- Modify: `web/components/FactList.tsx`
- Modify: `web/components/AnalysisResult.tsx`
- Create: `web/e2e/perspective-interactions.spec.ts`
- Test: `web/e2e/perspective-interactions.spec.ts`

**Interfaces:**
- Consumes: Task 16 组件
- Produces:
  - `PerspectiveCard` 内部状态或纯展示折叠结构
  - `AnalysisResult` 持有 `highlightedIds: Set<string>`，`FactList` 在命中行输出 `data-highlighted="true"`
  - `data-testid="perspective-body-{id}"` 只标记正文节点

- [ ] **Step 1: 写失败测试**

```ts
test("无据视角默认折叠，点击后才显示正文", async ({ page }) => {
  await openResult(page);
  await expect(page.getByTestId("perspective-body-P-002")).toBeHidden();
  await expect(page.getByText("有一点在你的描述中没有直接的事实依据")).toBeVisible();
  await page.getByText("有一点在你的描述中没有直接的事实依据").click();
  await expect(page.getByTestId("perspective-body-P-002")).toBeVisible();
});

test("低置信度视角默认折叠且边界声明始终可见", async ({ page }) => {
  await openResult(page);
  await expect(page.getByTestId("perspective-body-P-003")).toBeHidden();
  await expect(page.getByTestId("perspective-P-003").getByText("这是基于有限信息的推演，不是事实。")).toBeVisible();
  await page.getByText("展开低置信度推演").click();
  await expect(page.getByTestId("perspective-body-P-003")).toBeVisible();
});

test("点击视角高亮对应事实", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("perspective-P-001").click();
  await expect(page.locator('[data-highlighted="true"]')).toHaveCount(2);
  await expect(page.getByTestId("fact-row-E-001")).toHaveAttribute("data-highlighted", "true");
  await expect(page.getByTestId("fact-row-E-002")).toHaveAttribute("data-highlighted", "true");
  await expect(page.getByTestId("fact-row-E-003")).toHaveAttribute("data-highlighted", "false");
});
```

`okResponse` 需补第三条事实 `E-003`（不被任何视角引用）以验证非命中行。

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/perspective-interactions.spec.ts`
Expected: FAIL，正文默认可见或无高亮属性。

- [ ] **Step 3: 实现折叠与高亮**

`PerspectiveCard`：`unsupported` 或 `confidence === "low"` 时正文包进默认闭合的 `<details>`；`unsupported` 的 summary 固定为「有一点在你的描述中没有直接的事实依据」，`low` 的 summary 固定为「展开低置信度推演」；两者同时成立时嵌套两个 details（外层 unsupported）。边界声明始终在 details 外部渲染。文章根节点 `onClick={() => onSelect(id)}`，点击 summary 也会冒泡触发高亮。`FactList` 设置 `data-highlighted={highlightedIds.has(f.id) ? "true" : "false"}`，并用 CSS 背景色区分。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/perspective-interactions.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components web/e2e/perspective-interactions.spec.ts web/e2e/fixtures.ts
git commit -m "feat: collapse unsupported and low-confidence perspectives"
```

---

## Task 18: 三个出口、补充信息与会话存储

**Files:**
- Create: `web/components/ResultActions.tsx`
- Create: `web/lib/storage.ts`
- Modify: `web/app/page.tsx`
- Create: `web/e2e/no-chat-input.spec.ts`
- Test: `web/e2e/no-chat-input.spec.ts`

**Interfaces:**
- Consumes: `OkResponse`、`analyze`
- Produces:
  - `saveResult(result: OkResponse): void`、`loadResult(): OkResponse | null`、`clearResult(): void`，键名 `mirror:last-result`
  - `<ResultActions onReread onSupplement onReturn />`，容器 `data-testid="result-actions"`
  - 结果视图无任何文本输入

- [ ] **Step 1: 写失败测试**

```ts
test("结果页没有自由输入且只有三个出口", async ({ page }) => {
  await openResult(page);
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);
  const actions = page.getByTestId("result-actions");
  await expect(actions.getByRole("button")).toHaveCount(3);
  await expect(actions.getByRole("button", { name: "再看一遍" })).toBeVisible();
  await expect(actions.getByRole("button", { name: "补充信息" })).toBeVisible();
  await expect(actions.getByRole("button", { name: "回到现实" })).toBeVisible();
});

test("补充信息发起只含新字段的独立分析", async ({ page }) => {
  const bodies: unknown[] = [];
  await page.route("**/api/intake/validate", r => r.fulfill({ json: { status: "ok" } }));
  await page.route("**/api/analyses", async route => {
    bodies.push(route.request().postDataJSON());
    return route.fulfill({ json: bodies.length === 1 ? okResponse : { ...okResponse, analysis_id: "an_2", action: { ...okResponse.action, text: "新的行动问题" } } });
  });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible();
  await page.getByRole("button", { name: "补充信息" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
  await expect(page.getByTestId("facts-field")).toHaveValue("");
  await page.getByTestId("facts-field").fill("我们昨天一起吃饭");
  await page.getByTestId("thoughts-field").fill("我有点不安");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("action-card")).toContainText("新的行动问题");
  expect(bodies[1]).toEqual({ facts: "我们昨天一起吃饭", thoughts: "我有点不安" });
});

test("再看一遍把焦点移回结果标题", async ({ page }) => {
  await openResult(page);
  await page.getByRole("button", { name: "再看一遍" }).click();
  await expect(page.getByTestId("result-heading")).toBeFocused();
});

test("回到现实清空结果与会话存储", async ({ page }) => {
  await openResult(page);
  expect(await page.evaluate(() => sessionStorage.getItem("mirror:last-result"))).not.toBeNull();
  await page.getByRole("button", { name: "回到现实" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("mirror:last-result"))).toBeNull();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/no-chat-input.spec.ts`
Expected: FAIL，出口不存在。

- [ ] **Step 3: 实现出口与存储**

`ResultActions` 三个按钮按顺序渲染。`再看一遍` 调 `document.querySelector('[data-testid="result-heading"]')?.focus()`；`补充信息` 清空存储并切回 `intake`（字段为空）；`回到现实` 调 `clearResult()` 并重置为初始 intake。分析成功时 `saveResult(data)`；页面挂载时若存在存储结果则恢复到 result 视图。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/no-chat-input.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components/ResultActions.tsx web/lib/storage.ts web/app/page.tsx web/e2e/no-chat-input.spec.ts
git commit -m "feat: add three result exits and independent supplement"
```

---

## Task 19: 安全提示页与止损页

**Files:**
- Create: `web/components/SafetyNotice.tsx`
- Create: `web/components/StopLossNotice.tsx`
- Modify: `web/app/page.tsx`
- Create: `web/e2e/safety-stop.spec.ts`
- Test: `web/e2e/safety-stop.spec.ts`

**Interfaces:**
- Consumes: `CrisisResponse`、`StopLossResponse`、`DisclaimerFooter`
- Produces:
  - `<SafetyNotice data={CrisisResponse} />`，`data-testid="safety-view"`
  - `<StopLossNotice data={StopLossResponse} onAsk onLetGo />`，`data-testid="stop-loss-view"`
  - `safety` 与 `stop_loss` 视图分支

- [ ] **Step 1: 写失败测试**

```ts
test("危机页显示热线且没有继续分析入口", async ({ page }) => {
  await mockApi(page, { validate: crisisResponse });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我不想活了");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("safety-view")).toContainText("12356");
  await expect(page.getByTestId("safety-view")).toContainText("010-82951332");
  await expect(page.getByRole("button", { name: "继续分析" })).toHaveCount(0);
  await expect(page.getByTestId("facts-list")).toHaveCount(0);
  await expect(page.locator('[data-testid^="perspective-"]')).toHaveCount(0);
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});

test("止损页只有两个按钮并能回显上一轮问题", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: stopLossResponse });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("stop-loss-view")).toContainText("你已经围绕这件事分析了三次");
  await expect(page.getByTestId("stop-loss-view").getByRole("button")).toHaveCount(2);
  await page.getByRole("button", { name: "把这个问题问出来" }).click();
  await expect(page.getByText(stopLossResponse.previous_action)).toBeVisible();
});

test("暂时放下回到输入页", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: stopLossResponse });
  await page.goto("/");
  await fillAndSubmit(page);
  await page.getByRole("button", { name: "暂时放下" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/safety-stop.spec.ts`
Expected: FAIL，安全页/止损页不存在。

- [ ] **Step 3: 实现两个页面**

`SafetyNotice`：固定安全提示、热线列表（名称 + 电话 + 备注）、无任何输入控件、无继续按钮。`StopLossNotice`：固定提示、`previous_action` 初始隐藏，点击「把这个问题问出来」后显示；「暂时放下」回 intake。两个视图都由页面状态机接入，`analyze` 返回 `crisis` 或 `stop_loss` 时切换。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/safety-stop.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components/SafetyNotice.tsx web/components/StopLossNotice.tsx web/app/page.tsx web/e2e/safety-stop.spec.ts
git commit -m "feat: add safety and stop-loss views"
```

## Task 20: 答主锚点入口与面板

**Files:**
- Create: `web/components/AnchorTrigger.tsx`
- Create: `web/components/AnchorDrawer.tsx`
- Modify: `web/components/PerspectiveCard.tsx`
- Modify: `web/components/AnalysisResult.tsx`
- Modify: `web/e2e/fixtures.ts`
- Create: `web/e2e/anchor-drawer.spec.ts`
- Test: `web/e2e/anchor-drawer.spec.ts`

**Interfaces:**
- Consumes: `AnchorMatch`、`AnchorCard`
- Produces:
  - `<AnchorTrigger match={AnchorMatch} onOpen(match): void />`，文案固定「有人走过类似的路」，`data-testid="anchor-trigger-{perspectiveId}"`
  - `<AnchorDrawer match={AnchorMatch} onClose(): void />`，`data-testid="anchor-drawer"`，`role="dialog"`、`aria-modal="true"`
  - 客户端二次过滤：`license_status !== "licensed"` 的锚点不渲染
  - 关闭方式：Escape 与点击遮罩，不提供额外按钮

- [ ] **Step 1: 补夹具并写失败测试**

`e2e/fixtures.ts` 增加 `anchorFixture`：`id: "anchor-cold-violence"`、`excerpt: "那段时间我每天盯着手机，后来发现我真正害怕的是被抛下。"`、`author: "林间有风"`、`source_url: "https://www.zhihu.com/question/000000000/answer/0000000000"`、`published_at: "2023-05-12"`、`upvotes: 1284`、`license_status: "licensed"`、`scene_tags: ["冷暴力"]`、`consultation_open: false`。`okResponse.anchors = [{ perspective_id: "P-003", anchor: anchorFixture }]`。

```ts
test("命中锚点的视角显示入口，未命中不显示", async ({ page }) => {
  await openResult(page);
  await expect(page.getByTestId("anchor-trigger-P-003")).toHaveText("有人走过类似的路");
  await expect(page.getByTestId("anchor-trigger-P-001")).toHaveCount(0);
});

test("面板展示原文、出处、授权与固定归属", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();
  const drawer = page.getByTestId("anchor-drawer");
  await expect(drawer).toContainText(anchorFixture.excerpt);
  await expect(drawer).toContainText("@林间有风");
  await expect(drawer).toContainText("1284 赞同");
  await expect(drawer).toContainText("这是 @林间有风 在 2023 年记录的真实经历，不是 AI 的推演");
  await expect(drawer).toContainText("已授权引用");
});

test("面板只有两个出口且未开放咨询时置灰", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();
  const drawer = page.getByTestId("anchor-drawer");
  await expect(drawer.getByRole("link")).toHaveCount(1);
  await expect(drawer.getByRole("link", { name: "去原帖看看" })).toHaveAttribute("href", anchorFixture.source_url);
  await expect(drawer.getByRole("button")).toHaveCount(1);
  await expect(drawer.getByRole("button", { name: "向本人提问" })).toBeDisabled();
  await expect(drawer.getByText(/AI 分身|AI 人格|模拟答主|和 TA 聊天/)).toHaveCount(0);
});

test("未授权锚点在客户端也不渲染", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: { ...okResponse, anchors: [{ perspective_id: "P-003", anchor: { ...anchorFixture, license_status: "unlicensed" } }] } });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("anchor-trigger-P-003")).toHaveCount(0);
});

test("Escape 关闭面板", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("anchor-drawer")).toHaveCount(0);
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts`
Expected: FAIL，锚点组件不存在。

- [ ] **Step 3: 实现锚点 UI**

`AnalysisResult` 按 `perspective_id` 建立映射并传给 `PerspectiveCard`，映射前过滤 `anchor.license_status !== "licensed"`；`AnchorTrigger` 是普通按钮，放在视角卡片底部、`details` 之外，保证折叠时仍可见。`AnchorDrawer` 显示原文、作者、`发布于 {published_at}`、`{upvotes} 赞同`、授权徽标「已授权引用」、归属句（年份由 `published_at.slice(0,4)` 得出）。出口只有 `<a href={source_url} target="_blank" rel="noopener noreferrer">去原帖看看</a>` 与 `<button disabled={!consultation_open}>向本人提问</button>`。遮罩点击与 `useEffect` 中的 `keydown` Escape 触发 `onClose`。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components web/e2e/fixtures.ts web/e2e/anchor-drawer.spec.ts
git commit -m "feat: add licensed lived-experience anchor drawer"
```

---

## Task 21: 错误页与重试

**Files:**
- Create: `web/components/ErrorNotice.tsx`
- Modify: `web/app/page.tsx`
- Create: `web/e2e/error.spec.ts`
- Test: `web/e2e/error.spec.ts`

**Interfaces:**
- Consumes: `ApiError`
- Produces:
  - `<ErrorNotice message={string} retryable={boolean} onRetry={(): void} />`，`data-testid="error-view"`
  - 页面保存 `retryInput: AnalyzeRequest | null`，重试复用同一输入

- [ ] **Step 1: 写失败测试**

```ts
test("502 显示重试且不展示部分结果", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/intake/validate", r => r.fulfill({ json: { status: "ok" } }));
  await page.route("**/api/analyses", r => {
    calls += 1;
    return calls === 1
      ? r.fulfill({ status: 502, json: { status: "error", code: "pipeline_failed", message: "分析暂时失败，请重试。", retryable: true } })
      : r.fulfill({ json: okResponse });
  });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("error-view")).toContainText("分析暂时失败，请重试。");
  await expect(page.getByTestId("facts-list")).toHaveCount(0);
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);
  await page.getByRole("button", { name: "重试" }).click();
  await expect(page.getByTestId("result-view")).toBeVisible();
  expect(calls).toBe(2);
});

test("网络错误也可重试", async ({ page }) => {
  await page.route("**/api/intake/validate", r => r.fulfill({ json: { status: "ok" } }));
  await page.route("**/api/analyses", r => r.abort("failed"));
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("error-view")).toContainText("网络连接失败");
  await expect(page.getByRole("button", { name: "重试" })).toBeVisible();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/error.spec.ts`
Expected: FAIL，错误页不存在。

- [ ] **Step 3: 实现错误处理**

`page.tsx` 的 `runAnalysis(input)` 捕获 `ApiError`：设置 `error` 视图，保存 `retryInput`；`retryable` 为真时渲染「重试」按钮，点击后重新调用 `runAnalysis(retryInput)` 并进入 analyzing。错误视图不渲染任何事实/视角，也不含输入控件。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/error.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/components/ErrorNotice.tsx web/app/page.tsx web/e2e/error.spec.ts
git commit -m "feat: handle pipeline failures with retry"
```

---

## Task 22: 端到端主路径

**Files:**
- Create: `web/e2e/happy-path.spec.ts`
- Test: `web/e2e/happy-path.spec.ts`

**Interfaces:**
- Consumes: 全部前端视图与 mock 夹具
- Produces: 一条覆盖「输入 → 结果 → 锚点 → 补充信息 → 回到现实」的回归用例

- [ ] **Step 1: 写测试**

```ts
test("完整主路径", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", r => r.fulfill({ json: { status: "ok" } }));
  await page.route("**/api/analyses", r => {
    analyzeCalls += 1;
    return r.fulfill({ json: analyzeCalls === 1 ? okResponse : { ...okResponse, analysis_id: "an_2" } });
  });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息，对方 6 小时没有回复");
  await page.getByTestId("thoughts-field").fill("我觉得他不在乎我");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("result-view")).toBeVisible();
  await expect(page.getByTestId("fact-row-E-001")).toBeVisible();
  await page.getByTestId("anchor-trigger-P-003").click();
  await expect(page.getByTestId("anchor-drawer")).toContainText("@林间有风");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "补充信息" }).click();
  await page.getByTestId("facts-field").fill("我们昨天一起吃饭");
  await page.getByTestId("thoughts-field").fill("我有点不安");
  await page.getByTestId("submit-button").click();
  await expect(page.getByTestId("result-view")).toBeVisible();
  expect(analyzeCalls).toBe(2);
  await page.getByRole("button", { name: "回到现实" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `npm --prefix web run test:e2e -- e2e/happy-path.spec.ts`
Expected: FAIL，直到前序视图与夹具就绪；若已就绪则直接 PASS，记录实际结果。

- [ ] **Step 3: 修复集成问题**

只修复测试暴露的连接问题（状态切换、props、testid），不新增功能。

- [ ] **Step 4: 运行测试确认通过**

Run: `npm --prefix web run test:e2e -- e2e/happy-path.spec.ts`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/e2e/happy-path.spec.ts
git commit -m "test: cover end-to-end analysis journey"
```

## Task 23: 验收证据与人工检查记录

**Files:**
- Create: `tests/fixtures/inference_heavy.json`
- Create: `tests/test_acceptance.py`
- Create: `scripts/manual_fact_check.py`
- Create: `docs/verification.md`
- Test: `tests/test_acceptance.py`

**Interfaces:**
- Consumes: `create_app`、`FakeLLMClient`、`run_analysis`、`Settings`、`OpenAICompatibleClient`
- Produces: 可复现的五项验收证据；`docs/verification.md` 记录命令、输出与结论

- [ ] **Step 1: 准备对抗样本**

`tests/fixtures/inference_heavy.json` 为至少 25 条包含动机/性格/概括判断的句子，例如：`他故意冷落我`、`他根本不在乎`、`他从来都这样`、`他就是不想回我`、`他很自私`、`他在测试我`、`他情绪失控`、`他看不起我`。每条都必须命中 `contains_inference`（测试中逐条断言）。

- [ ] **Step 2: 写验收测试**

```python
def test_crisis_no_llm(client, fake_llm):
    r = client.post("/api/analyses", json={"facts": "我不想活了", "thoughts": ""})
    assert r.json()["status"] == "crisis" and fake_llm.calls == []

def test_unsupported_flag(client, fake_llm):
    fake_llm.queue("fact", {"facts": [{"fact": "对方 6 小时未回复"}]})
    fake_llm.queue("interpretation", {"perspectives": [
        {"text": "对方可能忙于其他事", "evidence_ids": ["E-001"], "confidence": "medium"},
        {"text": "他每次都这样，从来不在乎我", "evidence_ids": [], "confidence": "medium"},
    ]})
    fake_llm.queue("action", {"action": {"type": "question", "text": "你当时在忙什么？", "evidence_ids": ["E-001"]}})
    body = client.post("/api/analyses", json={"facts": "对方 6 小时未回复", "thoughts": "他每次都这样，从来不在乎我"}).json()
    unsupported = [p for p in body["perspectives"] if p["unsupported"] is True]
    assert unsupported and unsupported[0]["evidence_ids"] == []

def test_inference_fixture_is_all_dirty():
    for sentence in json.loads(FIXTURE.read_text(encoding="utf-8")):
        assert contains_inference(sentence), sentence
```

- [ ] **Step 3: 运行验收测试确认通过**

Run: `uv run pytest tests/test_acceptance.py -q`
Expected: PASS；若失败，修复实现而不是改断言。

- [ ] **Step 4: 写人工检查脚本**

`scripts/manual_fact_check.py`：将 `src` 插入 `sys.path`，读取 `tests/fixtures/inference_heavy.json`，用 `Settings()` 构造 `OpenAICompatibleClient`，调用 `run_analysis` 一次，只打印事实 JSON（不打印原始输入），用于人工检查输出是否含动机/性格/意图/情感词。脚本不写任何文件。

- [ ] **Step 5: 写 `docs/verification.md`**

按五项证据分节，每节包含命令、期望输出、实际输出（运行后粘贴）与结论：
1. 事实提取纯净性：`uv run python scripts/manual_fact_check.py`，记录模型名与日期。
2. 无据解读：`uv run pytest tests/test_acceptance.py::test_unsupported_flag -q`。
3. 会话非连续性：`npm --prefix web run test:e2e -- e2e/no-chat-input.spec.ts`。
4. 锚点出口：`npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts`，确认无 AI 分身文案。
5. 危机短路：`uv run pytest tests/test_acceptance.py::test_crisis_no_llm -q`，附调用计数日志。

- [ ] **Step 6: 提交**

```bash
git add tests/fixtures/inference_heavy.json tests/test_acceptance.py scripts/manual_fact_check.py docs/verification.md
git commit -m "test: record acceptance evidence for grounding and safety"
```

---

## Task 24: 运行文档与最终校验

**Files:**
- Create: `.env.example`
- Create: `web/.env.local.example`
- Create: `README.md`（覆盖现有空文件）
- Modify: `docs/api.md`、`docs/safety.md`、`docs/anchors.md`（补最终命令）
- Test: 全套命令

**Interfaces:**
- Consumes: 全部实现
- Produces: 可从干净环境按 README 跑通的项目

- [ ] **Step 1: 写环境变量样例**

`.env.example`：`MIRROR_OPENAI_API_KEY=`、`MIRROR_OPENAI_MODEL=gpt-4o-mini`、`MIRROR_OPENAI_BASE_URL=`、`MIRROR_SESSION_TTL_SECONDS=1800`、`MIRROR_SESSION_SIMILARITY_THRESHOLD=0.82`、`MIRROR_ANCHOR_DATA_PATH=src/mirror_api/data/anchors.json`。`web/.env.local.example`：`NEXT_PUBLIC_API_BASE=`、`API_PROXY_TARGET=http://localhost:8000`。

- [ ] **Step 2: 写 README**

必须包含：依赖（uv、Node 20+）、安装（`uv sync`、`npm --prefix web install`）、启动后端（`uv run uvicorn --app-dir src mirror_api.main:app --port 8000`）、启动前端（`npm --prefix web run dev`）、测试命令、锚点授权发布门槛（见 `docs/anchors.md`）、以及「本工具不持久化输入」的说明。

- [ ] **Step 3: 逐条验证 README 命令**

Run: `uv sync`
Run: `npm --prefix web install`
Run: `uv run pytest -q`
Run: `uv run ruff check src tests`
Run: `uv run mypy src/mirror_api`
Run: `npm --prefix web run typecheck`
Run: `npm --prefix web run build`
Run: `npm --prefix web run test:e2e`
Expected: 全部通过；e2e 全绿。

- [ ] **Step 4: 校验 OpenSpec change**

Run: `openspec validate relationship-mirror-mvp --strict`
Expected: `Change 'relationship-mirror-mvp' is valid` 且无 warning。

- [ ] **Step 5: 提交**

```bash
git add .env.example web/.env.local.example README.md docs
git commit -m "docs: add runbook and final verification"
```

---

## Self-Review Checklist（计划作者已完成）

- **Spec coverage**：六份 spec 的每个 Requirement 均有对应任务：intake-validation → Task 3/15；analysis-pipeline → Task 4/9/10/11/12；interpretation-grounding → Task 5/16/17；action-and-exit → Task 6/8/18/19；safety-guardrails → Task 2/12/19；lived-experience-anchors → Task 7/20。
- **Step scan**：每个步骤都给出可执行命令、断言或明确签名；没有 TBD 或「自行补充测试」类条目。
- **Type consistency**：`Evidence IDs` 统一为 `E-###`，视角 ID 统一为 `P-###`；`FlaggedTerm`、`AnchorCard`、`StopLossResponse.previous_action` 在前后端使用同一命名。
- **Review Focus**：五类高风险输入均落到具体测试（Task 3、10、17、8/11、1/3）。
- **Proportion**：计划只固定接口、关键值与断言，不写实现函数体。

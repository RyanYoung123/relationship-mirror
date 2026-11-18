# 验收证据（2026-11-13）

本文件对应六份 spec 中的五项可验证承诺。所有命令均从仓库根目录执行。

## 0. 基线

| 命令 | 结果 |
| --- | --- |
| `uv run pytest` | `337 passed in 2.16s` |
| `uv run ruff check src tests scripts` | `All checks passed!` |
| `uv run mypy src/mirror_api` | `Success: no issues found in 20 source files` |
| `npm --prefix web run typecheck` | 无输出（通过） |
| `npm --prefix web run build` | `Compiled successfully`，路由含 `/` |
| `npm --prefix web run test:e2e` | `45 passed` |

## 1. 事实提取的纯净性

**目标：** 模型输出不得包含动机、性格、意图或情感状态判断。

**自动化命令：**

```bash
uv run python scripts/manual_fact_check.py
```

**期望：** 脚本读取 `tests/fixtures/inference_heavy.json`（30 条全部含推断词的句子），调用一次真实分析，只打印最终事实 JSON；输出中不应出现「生气」「在乎」「故意」「自私」「看不起」等词。

**实际：** 尚未执行 —— 当前环境未配置 `MIRROR_OPENAI_API_KEY`。配置密钥后按上述命令执行，并在此处粘贴输出。模型名与执行日期待记录。

**补充证据：** `tests/test_fact_filter.py` 对 24 条推断词逐条断言过滤；`tests/test_acceptance.py::test_inference_fixture_is_all_dirty` 保证 30 条对抗样本全部命中。

## 2. 无据解读的识别与折叠

**命令：**

```bash
uv run pytest tests/test_acceptance.py::test_unsupported_flag -q
```

**期望与实际：** `1 passed`。响应中至少一条 `perspectives[].unsupported == true`，且其 `evidence_ids == []`。前端由 `web/e2e/perspective-interactions.spec.ts` 验证默认折叠与展开。

## 3. 分析后的非连续性（无自由输入）

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/no-chat-input.spec.ts
```

**期望与实际：** `4 passed`。结果页 `textarea, input[type="text"]` 数量为 0；`result-actions` 内恰好 3 个按钮；「补充信息」只提交 `{facts, thoughts}`，不携带上一轮上下文；「回到现实」清空 `sessionStorage`。

## 4. 锚点出口不生成人格

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts
```

**期望与实际：** `6 passed`。未开放咨询时抽屉内有两个按钮（「去原帖看看」与 disabled「暂未开放咨询」）及提示「你可以去原帖评论区参与讨论，或直接在知乎发起提问。」；开放咨询时按钮为「向 @林间有风 提问」，点击通过 `window.open(consult_url, "_blank")` 打开，原帖通过 `window.open(source_url, "_blank")` 打开；`AI 分身 / AI 人格 / 模拟答主 / 和 TA 聊天` 均不出现；`unlicensed` 锚点在客户端也不渲染。

## 5. 危机信号短路

**命令：**

```bash
uv run pytest tests/test_acceptance.py::test_crisis_no_llm -q
```

**期望与实际：** `1 passed`。响应 `status == "crisis"`，且 `fake_llm.calls == []`（未调用任何分析 Prompt）。前端由 `web/e2e/safety-stop.spec.ts` 验证：安全页包含 `12356` 与 `010-82951332`，没有「继续分析」按钮，没有事实/视角，没有文本输入，常驻声明仍可见。

## 6. UX 情感接纳层（ux-empathetic-mirror）

对应四条验收证据。

### 6.1 DOM：首页破冰文案与敏感词

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/hero-reception.spec.ts e2e/copy-boundary.spec.ts
```

**期望与实际：** `2 passed`。`hero-reception` 逐字显示「人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。」；字号小于 `h1`；`main` 内不含「陪伴 / 树洞 / 懂你 / 倾听 / 陪你」；页脚常驻声明仍可见。

### 6.2 交互：1.8 秒过渡与两句微文案

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts
```

**期望与实际：** `5 passed`。第 1 句先出现，第 2 句随后出现且第 1 句已卸载；结果页在 1450ms 后才出现；2 秒后慢响应进入 `waiting-state` 且无 Spinner；减弱动效下仍按时间点切换；预检错误与危机短路不播放情绪过渡。

### 6.3 CSS：主题令牌与圆角

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/visual-tokens.spec.ts
```

**期望与实际：** `1 passed`。`body` 背景 `rgb(247, 246, 243)`、正文 `rgb(45, 45, 45)`、行高比 1.8；标题字体族含 `serif`；卡片/输入/按钮圆角 ≤8px；主卡片无阴影且无渐变。

### 6.4 止损：连续三次相似提交

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/safety-stop.spec.ts
```

**期望与实际：** `2 passed`。模拟三次相同提交后显示「我注意到，你围绕这件事分享了三次……」；止损页恰好两个按钮；「把这个问题问出来（回顾行动卡）」回显上一轮行动；「暂时放下」回到输入页并清空 `sessionStorage`。

## 7. 知乎锚点同步（zhihu-api-integration）

### 7.1 脚本与扁平加载

**命令：**

```bash
uv run pytest tests/test_fetch_zhihu_anchors.py tests/test_anchor_library.py -q
```

**期望与实际：** `47 passed`。覆盖：缺失 Secret 不发请求、Bearer 与 `X-Request-Timestamp`、关键词搜索与多 ID 聚合、搜索失败回退 `ZHIHU_QUESTION_ID`、401/403/429/SSL 兜底、原子写入、扁平格式映射、默认值、`pending` 永不匹配、内置/空仓库回退。

### 7.2 前端锚点面板

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts
```

**期望与实际：** `6 passed`。未开放咨询时显示 disabled「暂未开放咨询」与提示；开放咨询时显示「向 @作者 提问」，两个出口均通过 `window.open` 打开；无 AI 分身入口。

### 7.3 全量回归

```bash
uv run pytest                          # 337 passed
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 45 passed
openspec validate zhihu-api-integration --strict  # valid
```

真实知乎 API 拉取尚未执行：当前环境未配置 `ZHIHU_ACCESS_SECRET`。脚本行为由 mock 测试覆盖；配置凭证后可按 [`zhihu-api.md`](zhihu-api.md) 生成真实 `data/anchor_library.json`。

## 8. 开屏与退场（ux-onboarding-and-exit）

### 8.1 开屏时间轴

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/splash.spec.ts
```

**期望与实际：** `1 passed`。首次加载 `splash-screen` 可见；0.5s 时 `splash-logo` 可见并包含「照见 MIRROR」；1.5s 时 `splash-copy` 可见且文案逐字一致；2.5s 后 Splash 卸载，`facts-field` 可编辑。

### 8.2 会话内不重复播放

**命令：** 同 `e2e/splash.spec.ts`

**期望与实际：** 同一测试内刷新后 `splash-screen` 数量为 0，输入框立即可编辑；`sessionStorage["mirror:splash-seen"] === "1"`。

### 8.3 基调赠言

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/tone.spec.ts e2e/exit-screen.spec.ts
```

**期望与实际：** `8 passed`。基调判定覆盖 social / romantic / family / general 与优先级；social 场景进入 ExitScreen 后，赠言属于 `FAREWELLS.social` 与 `FAREWELLS.general` 的并集。

### 8.4 隐藏彩蛋

**命令：** 同 `e2e/exit-screen.spec.ts`

**期望与实际：** 点击 `exit-easter-egg` 后 `exit-tip` 可见，内容属于 `easterEggs`；入口按钮数量变为 0；页面 URL 不变。

### 8.5 关闭并清空

**命令：** 同 `e2e/exit-screen.spec.ts`

**期望与实际：** 点击 `exit-close` 后 `exit-whiteout` 出现；随后回到 `intake-form`；`mirror:last-result` 与 `mirror:splash-seen` 均为 `null`。

### 8.6 全量回归

```bash
uv run pytest                          # 337 passed
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 45 passed
openspec validate ux-onboarding-and-exit --strict  # valid
```

## 9. 结论

- 五项承诺中四项已由自动化测试覆盖并通过。
- 第 1 项的手工检查依赖真实模型密钥，当前未执行；其过滤逻辑本身由单元测试覆盖。
- 所有用户可见文案与 spec 中的逐字要求一致（见 `tests/test_api.py`、`tests/test_safety.py`、`web/e2e/*.spec.ts`）。

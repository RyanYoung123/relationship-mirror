# 验收证据（2026-11-24）

本文件记录当前可验证承诺的命令与结果。所有命令均从仓库根目录执行。

## 0. 基线

| 命令 | 结果 |
| --- | --- |
| `uv run pytest` | `375 passed, 1 skipped in 1.95s` |
| `uv run ruff check src tests scripts` | `All checks passed!` |
| `uv run mypy src/mirror_api` | `Success: no issues found in 27 source files` |
| `npm --prefix web run typecheck` | 无输出（通过） |
| `npm --prefix web run build` | `Compiled successfully`，路由含 `/` |
| `npm --prefix web run test:e2e` | `56 passed` |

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

## 4. 锚点索引不展示正文、不生成人格

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**期望与实际：** `12 passed`。有索引时结果页显示统一入口；面板只包含 `@答主`、`《问题标题》`、前端生成的场景标签与每卡唯一出口「去知乎看看完整经历」；点击只通过 `window.open(answer_url, "_blank")` 打开原帖；面板不含原文、摘要、咨询或 AI 分身入口。空索引显示「暂时没有找到完全匹配的经历。[去知乎直接搜索‘冷暴力’]」并通过 `window.open` 打开知乎搜索页；无关键词时使用 `关系沟通`。标签只来自 `anchor_keywords`，不来自 API 标题或摘要。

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

## 7. 知乎 CLI 索引（zhihu-cli-integration）

### 7.1 CLI 执行、配额与清洗

**命令：**

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_zhihu_cli.py \
  tests/test_cli_quota.py tests/test_anchor_index.py -q
```

**期望与实际：** `47 passed`。覆盖：关键词确定性映射与最多 3 个；可执行文件读取 `ZHIHU_CLI_COMMAND`、为空回退 `zhihu-cli` 并警告；固定 `search zhihu`、`--query`、`--count`（1–10，默认 5）；`shell=False`、3 秒超时；非 0 退出、超时、缺失可执行文件、非法 JSON；每日配额与 UTC 跨日重置；只保留三个索引字段并丢弃 `Content` / `Summary` / HTML；服务层吸收异常且日志不含关键词、stdout、stderr。

### 7.2 前端索引面板与空态

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**期望与实际：** `12 passed`。索引面板、唯一出口、`window.open` 跳转、空态直搜、默认关键词与 Escape 关闭全部通过。

### 7.3 本机 CLI 语法确认

```bash
zhihu-cli --help
# 输出示例：
# zhihu-cli search zhihu --query "AI Agent" --count 10
```

实际构造并断言：

```text
zhihu-cli.exe search zhihu --query 冷暴力 --count 5
```

### 7.4 全量回归

```bash
uv run pytest                          # 375 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 27 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 56 passed
openspec validate relationship-aware-anchor-query --strict  # valid
```

### 7.5 具体关键词与 used_keyword（concrete-anchor-keywords）

**后端命令：**

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_anchor_index.py \
  tests/test_api.py -q
```

**实际：** `54 passed`。覆盖：

- `男朋友不回消息` → `男朋友 不回消息`
- `同事抢了我的项目功劳` → `同事 抢功`，即使场景标签含 `边界不清`
- `父母总是否定我、贬低我` → `父母 贬低`
- 抽象词不进入检索；没有具体词时 `used_keyword = null`
- 真实 CLI `Data.Items[].AuthorName` 清洗
- `ContentType == "Answer"` 过滤，Article 跳过
- `used_keyword` 在 CLI 成功、无词、配额耗尽、CLI 失败四种分支

**前端命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**实际：** `13 passed`。覆盖 `anchor_keywords` 与 `used_keyword` 故意不一致时仍使用 `used_keyword`，以及 `null` 时只显示主句、没有搜索入口。

**真实召回：**

```powershell
$env:ZHIHU_CLI_LIVE="1"
$env:ZHIHU_CLI_COMMAND="C:\Users\luffy\AppData\Local\ZhihuCLI\current\zhihu-cli.exe"
uv run pytest tests/test_zhihu_cli_live.py -q
```

**实际：** `1 passed`。三个场景各返回至少 1 条 Answer，消耗 3 次 CLI 配额。

### 7.6 语义重排（semantic-anchor-rerank）

**后端命令：**

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_anchor_index.py \
  tests/test_anchor_rerank.py tests/test_prompts.py tests/test_api.py -q
```

**实际：** `90 passed`。覆盖：

- `对象因为太忙而没回消息` → `对象 不回消息`
- 伴侣忙碌 vs 陌生人厌烦 → 丢弃
- 伴侣忙碌 vs 伴侣忙碌 → 保留
- 职场抢功 vs 职场抢功 → 保留
- 家庭控制 vs 伴侣控制 → 丢弃
- `keep=true` 但关系或冲突不一致 → 仍丢弃
- 全部候选丢弃 → 空 `anchor_indexes`，200
- 重排超时/报错 → 空 `anchor_indexes`，200
- `ContentText` 不进入 `AnchorIndex`、API、日志
- fake reranker 注入，不调用真实 LLM

**前端命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**实际：** `13 passed`。重排为空时沿用既有 `used_keyword` 空态，无需改前端契约。

**性能记录：**

- fake reranker 路径的本地开销低于 1ms；真实耗时取决于模型供应商与网络。
- 默认超时 5 秒，失败 fail-closed；日志记录 `stage=anchor_rerank`、`duration_ms`、`candidates`、`kept`。
- 真实模型 p95 待部署环境测量；若超出预算，后续单独提案与 action 阶段并行，不在本 change 中改造 pipeline 并发。

### 7.7 关系上下文与锚点重匹配（relationship-aware-anchor-query）

**后端命令：**

```bash
uv run pytest tests/test_relationship.py tests/test_rematch_limiter.py \
  tests/test_keyword_extractor.py tests/test_anchor_index.py \
  tests/test_anchor_rerank.py tests/test_api.py -q
```

**实际：** `101 passed`。覆盖：

- facts 显式「男朋友」不返回 `needs_relationship`
- 只有「他」时返回 `needs_relationship`，不调用 LLM
- facts 只有「他」但 thoughts 写「男朋友」时使用「男朋友」
- 多个不同类型关系词时要求澄清
- 只有关系主体「男朋友」时输出 `男朋友 不回消息`
- `unknown` 不调用 CLI，返回 `needs_relationship`
- 其他关系映射：前男友→romantic、婆婆→family、房东→stranger
- rematch 只调用 CLI/rerank，不调用三次分析 LLM
- rematch 每 analysis 最多 2 次；unknown 不计次
- rematch 429、ContentText 不泄露

**前端命令：**

```bash
npm --prefix web run test:e2e -- e2e/intake.spec.ts e2e/anchor-index.spec.ts
```

**实际：** `15 passed`。覆盖：

- 缺少关系时先显示关系选择器，不调用分析接口
- 选择「男朋友」后提交 `relationship_type=romantic`、`relationship_subject=男朋友`
- 「其他」输入「婆婆」自动映射为 family，并保留具体关系
- `anchor_status=needs_relationship` 时无直搜，只显示「补充关系后再匹配」
- 补充关系后只调用 `/api/anchors/rematch`，不重新调用 `/api/analyses`

**全量回归：**

```bash
uv run pytest                          # 375 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 27 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 56 passed
openspec validate relationship-aware-anchor-query --strict  # valid
```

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
uv run pytest                          # 375 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 27 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 56 passed
openspec validate --all --strict       # 11 passed
```

## 9. 结论

- 五项承诺均已有自动化测试覆盖；第 1 项的真实模型手工检查仍依赖 `MIRROR_OPENAI_API_KEY`。
- 锚点链路已从静态文件/HTTP 同步切换为官方 CLI 索引，只返回三个字段并外跳知乎。
- 所有用户可见文案与 spec 中的逐字要求一致（见 `tests/test_api.py`、`tests/test_safety.py`、`web/e2e/*.spec.ts`）。

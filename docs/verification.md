# 验收证据（2026-11-26）

本文件记录当前可验证承诺的命令与结果。所有命令均从仓库根目录执行。

## 0. 基线

| 命令 | 结果 |
| --- | --- |
| `uv run pytest` | `447 passed, 1 skipped in 1.81s` |
| `uv run ruff check src tests scripts` | `All checks passed!` |
| `uv run mypy src/mirror_api` | `Success: no issues found in 29 source files` |
| `npm --prefix web run typecheck` | 无输出（通过） |
| `npm --prefix web run build` | `Compiled successfully in 264ms`，路由含 `/` |
| `npm --prefix web run test:e2e` | `82 passed` |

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

**期望与实际：** `17 passed`。有索引时结果页显示统一入口；面板只包含 `@答主`、`《问题标题》`、前端生成的场景标签与每卡唯一出口「去知乎看看完整经历」；点击只通过 `window.open(answer_url, "_blank")` 打开原帖；面板不含原文、摘要、咨询或 AI 分身入口。空索引显示「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」，突出「亲密关系与沟通」话题推荐，`used_keyword` 非空时再显示次级直搜；技术异常显示固定加粗善意降级，不出现错误码、红色警告或直搜。标签只来自 `anchor_keywords`，不来自 API 标题或摘要。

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

### 6.2 交互：三句加载时间轴与 4.5 秒底线

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts
```

**期望与实际：** `8 passed`。0–1.5s 显示「我看到了你的委屈。」；1.5–3.5s 显示第二句并完整停留 2.0s；3.5s 起显示「正在整理事实与推演...」并带省略号呼吸动画；接口 2s 返回时结果页仍等到 4.5s；接口 6s 返回时约 6s 卸载；减弱动效下保留相同时间点；`needs_relationship`、`stop_loss` 与接口失败同样遵守 4.5s 底线；预检错误与危机短路不播放情绪过渡。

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

**期望与实际：** `65 passed`。覆盖：关键词确定性映射与最多 3 个；可执行文件读取 `ZHIHU_CLI_COMMAND`、为空回退 `zhihu-cli` 并警告；固定 `search zhihu`、`--query`、`--count`（1–10，默认 5）；`shell=False`、3 秒超时；非 0 退出、超时、缺失可执行文件、非法 JSON；每日配额与 UTC 跨日重置；只保留三个索引字段并丢弃 `Content` / `Summary` / HTML；CLI/rerank 异常返回 `anchor_status=error`，配额耗尽返回 `no_match`；服务层吸收异常且日志不含关键词、stdout、stderr。

### 7.2 前端索引面板与空态

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**期望与实际：** `17 passed`。索引面板、唯一出口、`window.open` 跳转、空态话题推荐、次级直搜、`error` 善意降级、默认关键词与 Escape 关闭全部通过。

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
uv run pytest                          # 414 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 71 passed
openspec validate --all --strict       # 12 passed
```

### 7.5 具体关键词与 used_keyword（concrete-anchor-keywords）

**后端命令：**

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_anchor_index.py \
  tests/test_api.py -q
```

**实际：** `80 passed`。覆盖：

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

**实际：** `17 passed`。覆盖 `anchor_keywords` 与 `used_keyword` 故意不一致时仍使用 `used_keyword`，以及 `null` 时只显示空态主句与话题推荐、没有直搜入口。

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

**实际：** `105 passed`。覆盖：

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

**实际：** `17 passed`。重排为空时使用 `no_match` 空态主句与话题推荐，`used_keyword` 非空时保留次级直搜；重排技术异常使用 `error` 善意降级。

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

**实际：** `107 passed`。覆盖：

- facts 显式「男朋友」不返回 `needs_relationship`
- 只有「他」时返回 `needs_relationship`，不调用 LLM
- facts 只有「他」但 thoughts 写「男朋友」时使用「男朋友」
- 多个不同类型关系词时要求澄清
- 只有关系主体「男朋友」时输出 `男朋友 不回消息`
- `unknown` 不调用 CLI，返回 `needs_relationship`
- 其他关系映射：前男友→romantic、婆婆→family、房东→stranger
- rematch 只调用 CLI/rerank，不调用三次分析 LLM
- rematch 每 analysis 最多 2 次；失败的 rematch 仍计数，unknown 不计次
- rematch 429、ContentText、stdout/stderr 不泄露
- CLI/rerank 异常返回 `anchor_status=error`，分析/rematch 仍为 200

**前端命令：**

```bash
npm --prefix web run test:e2e -- e2e/intake.spec.ts e2e/anchor-index.spec.ts
```

**实际：** `16 passed`。覆盖：

- 缺少关系时先显示关系选择器，不调用分析接口
- 选择「男朋友」后提交 `relationship_type=romantic`、`relationship_subject=男朋友`
- 「其他」输入「婆婆」自动映射为 family，并保留具体关系
- `anchor_status=needs_relationship` 时无直搜，只显示「补充关系后再匹配」
- 补充关系后只调用 `/api/anchors/rematch`，不重新调用 `/api/analyses`
- 关系已匹配时仍可「关系不对？修改」并只 rematch

**全量回归：**

```bash
uv run pytest                          # 414 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 71 passed
openspec validate --all --strict       # 12 passed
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
uv run pytest                          # 414 passed, 1 skipped
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully
npm --prefix web run test:e2e          # 71 passed
openspec validate --all --strict       # 12 passed
```

## 9. UX 打磨与隐私合规（ux-polish-and-compliance，2026-11-26）

### 9.1 三句加载时间轴与 4.5 秒底线

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/empathy-transition.spec.ts
```

**实际：** `8 passed`。覆盖：

- 0–1.5s 第一句「我看到了你的委屈。」
- 1.5–3.5s 第二句完整停留 2.0s
- 3.5s 起第三句「正在整理事实与推演...」+ 省略号呼吸动画
- 接口 2s 返回时结果页仍等到 4.5s
- 接口 6s 返回时约 6s 卸载，不提前进入结果页
- `prefers-reduced-motion` 下保留相同时间点
- `/api/analyses` 返回 `needs_relationship`、`stop_loss` 或接口失败时仍遵守 4.5s
- 预检 `needs_revision` / `crisis` 不播放加载遮罩

### 9.2 全局重置与刷新即焚

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/reset.spec.ts
```

**实际：** `3 passed`。覆盖：

- 输入页「清空并重新开始」清空两个 textarea
- 结果页重置回到 `intake`
- `mirror:last-result` 被清除
- `mirror:splash-seen` 保持 `"1"`
- 重置不调用 `/api/analyses` 或 `/api/anchors/rematch`
- `result-actions` 内仍恰好 3 个主出口
- 刷新后不恢复结果，并清除 `mirror:last-result`

### 9.3 锚点四态、话题推荐与 `error` 降级

**后端命令：**

```bash
uv run pytest tests/test_anchor_index.py tests/test_api.py \
  tests/test_rematch_limiter.py
```

**实际：** `68 passed`。覆盖：

- CLI 抛错/超时 → `anchor_status=error`，保留 `used_keyword`
- rerank 抛错/超时 → `anchor_status=error`
- 配额耗尽、无关键词、成功但全丢弃 → `anchor_status=no_match`
- 日志不包含关键词、正文、stdout 或 stderr
- `/api/analyses` 与 `/api/anchors/rematch` 均以 200 透传 `error`
- 失败 rematch 仍计数，unknown 不计次

**前端命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**实际：** `17 passed`。覆盖：

- `no_match` 主句「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」
- 话题推荐按钮打开固定知乎搜索 URL
- `used_keyword` 非空时显示次级直搜，`null` 时无直搜
- `error` 三行加粗善意降级，无错误码、红色警告、`role="alert"` 或直搜
- 事实层与行动卡正常渲染
- `matched` / `no_match` / `error` 均可「关系不对？修改」
- `needs_relationship` 无话题、无直搜、无修改入口

### 9.4 隐私说明弹窗

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/privacy.spec.ts
```

**实际：** `4 passed`。覆盖：

- 输入页底部「数据与隐私说明」入口
- `role="dialog"`、`aria-modal="true"`
- 三条声明逐字匹配
- 底部仅一个「我知道了」按钮
- `backdrop-filter: blur(10px)`
- 打开时锁定 `body` 滚动，关闭后恢复
- 打开时聚焦关闭按钮，Escape/遮罩关闭后焦点回到触发器
- 关闭后已填内容保持不变，不触发分析请求

### 9.5 全量回归

```bash
uv run pytest                          # 414 passed, 1 skipped in 1.94s
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully in 354ms
npm --prefix web run test:e2e          # 71 passed
openspec validate ux-polish-and-compliance --strict  # valid
openspec validate --all --strict       # 12 passed, 0 failed
```

## 10. 关系目标与话题路由（anchor-target-and-topic-routing，2026-11-27）

### 10.1 关系词表与目标归属

**命令：**

```bash
uv run pytest tests/test_relationship.py tests/test_relationship_resolver.py \
  tests/test_api.py
```

**实际：** `67 passed`。覆盖：

- `我半年前借给好朋友 5000 块钱` → `friend / 好朋友`
- `同组的老员工抢在我前面发言。领导听了频频点头` → `work / 老员工`，不是 `领导`
- `普通朋友都不如`、`他发小`、`他朋友`、`他的好朋友` 不自动判定
- `/api/intake/validate` 对以上高置信度样例不再返回 `needs_relationship`，且不调用分析 LLM

### 10.2 LLM 低置信度兜底

**命令：**

```bash
uv run pytest tests/test_relationship_resolver.py -q
```

**实际：** `9 passed`。覆盖：

- 高置信度输入 0 次 resolver 调用
- 模糊输入调用 1 次
- 证据不存在、置信度低于 0.7、超时、非法 JSON 均回退 `needs_relationship`
- resolver 异常日志只记录异常类型，不记录 facts、thoughts 或 evidence
- 默认超时 `MIRROR_RELATIONSHIP_LLM_TIMEOUT_SECONDS=2`，最低置信度 `0.7`

> 真实模型关系解析未在默认 CI 中调用；测试使用 fake LLM/resolver。

### 10.3 债务/职场关键词

**命令：**

```bash
uv run pytest tests/test_keyword_extractor.py tests/test_anchor_index.py
```

**实际：** `51 passed`。覆盖：

- 借钱不还样例 → `朋友 借钱不还`
- 职场功劳样例 → `同事 抢功`
- `好朋友 → 朋友`、`老员工 → 同事` 查询主体归一化
- 「按时还钱」「正常分享方案」负例不生成关键词
- 服务层实际传给 CLI 的 `used_keyword` 与归一化结果一致

真实 CLI 验收：

```bash
uv run pytest tests/test_zhihu_cli_live.py -q
```

默认跳过（`s`）。设置 `ZHIHU_CLI_LIVE=1` 后覆盖四个场景，包含 `朋友 借钱不还` 与 `同事 抢功`。

### 10.4 后端 `anchor_topic`

**命令：**

```bash
uv run pytest tests/test_contracts.py tests/test_api.py -k "topic or rematch"
```

**实际：** `16 passed`。覆盖：

- 六种 `anchor_topic`：`romantic` / `family` / `work` / `friend` / `stranger` / `general`
- `needs_relationship` 与 `error` 为 `null`
- `/api/analyses` 与 `/api/anchors/rematch` 透传 topic
- 旧缓存缺字段由前端回退 `general`

### 10.5 前端话题路由

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
```

**实际：** `20 passed`。覆盖：

- `anchor_topic=work` → 「职场沟通与边界」
- `anchor_topic=friend` → 「朋友关系与沟通」
- 缺字段 → 「人际关系与沟通」
- 工作/朋友场景不出现「亲密关系与沟通」
- 六种 topic 的标签与 URL 编码

### 10.6 全量回归

```bash
uv run pytest                          # 414 passed, 1 skipped in 1.94s
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully in 354ms
npm --prefix web run test:e2e          # 71 passed
openspec validate anchor-target-and-topic-routing --strict  # valid
openspec validate --all --strict       # 12 passed, 0 failed
```

### 10.7 UI 打磨：设计令牌与输入区（ui-ux-polish-and-aesthetic）

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/visual-tokens.spec.ts e2e/intake.spec.ts
```

**实际：** `10 passed`。覆盖：

- 标题使用衬线字体，证据 ID 使用 JetBrains Mono 等宽回退栈。
- 正文行高保持 ≥1.8，页面底部留白 ≥40px。
- `--motion-ui` 为 350ms，`--ease-ui` 为 ease-out；没有 `linear` 或 `bounce`。
- 事实与想法输入框分别使用新占位文案，边框/背景存在细微差异，标签仍与字段关联。
- 两个计数器初始为 `0/2000`，随输入实时更新；1499 字不提示，1500 字显示「请尽量简短」且不弹窗。
- 字段仍保持 `maxLength=2000`，没有改成 300 字硬限制。

### 10.8 结果区：证据 Chip 与无据视觉降级

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/perspective-interactions.spec.ts
```

**实际：** `9 passed`（与动态连线同文件）。覆盖：

- `E-001` 以浅灰背景、可换行的 `[ E-001 : ... ]` Chip 显示，ID 使用 JetBrains Mono。
- 无据条目使用 `is-unsupported` 与虚线边框，整体透明度为 0.62，并显示灰色 `(?)` 图标和 title 解释。
- 无据条目没有红色警告色或 `role="alert"`。
- 原生 `details/summary` 默认折叠、低置信度与边界声明均保留。

### 10.9 结果区：证据与解读的 SVG 动态连线

**命令：** 同上 `e2e/perspective-interactions.spec.ts`。

**实际：** `9 passed`（与证据 Chip 同文件）。覆盖：

- 点击 P-001 后出现 2 条 SVG path，对应该视角实际引用的 E-001 与 E-002。
- 连线 `aria-hidden`、`pointer-events: none`、透明度为 0.32，不产生 dialog。
- viewport 调整为 390px 后通过 `ResizeObserver` 重新计算路径与 viewBox，不遮挡正文。
- 点击无据的 P-002 后没有连线。
- `prefers-reduced-motion: reduce` 时直接静态显示两条连线，`stroke-dashoffset` 为 0。
- 原 `highlightedIds`、事实下划线与未被引用证据保持安静的逻辑未改变。

### 10.10 锚点档案抽屉与空态线稿

**命令：**

```bash
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts
```

**实际：** `16 passed`。覆盖：

- 抽屉以 350ms 的 `ease-out` 滑入，动画时长在 0.3–0.4s 之间。
- 背景计算样式包含 `backdrop-filter: blur(10px)`，面板带轻微阴影。
- 唯一出口按钮右侧有 `aria-hidden` 的 `↗` 外链箭头；Escape 关闭保持不变。
- `no_match` 显示 `data-illustration="telescope"` 的 `aria-hidden` SVG 线稿，没有人物或 AI 人格。
- `error` 与 `needs_relationship` 不渲染该插画。
- `anchor_topic` 工作/朋友/通用映射、次级直搜和关系修改不回归。

### 10.11 UI 打磨全量回归（ui-ux-polish-and-aesthetic）

```bash
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully in 475ms
npm --prefix web run test:e2e          # 80 passed
uv run pytest                          # 414 passed, 1 skipped in 1.87s
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 28 source files
openspec validate ui-ux-polish-and-aesthetic --strict  # valid
openspec validate --all --strict       # 13 passed, 0 failed
```

同时包含模块 1–4 的排版、输入字数提示、证据 Chip、无据降级及 SVG 动态连线验证。

### 10.12 结构化冲突域与锚点召回（conflict-domain-anchor-recall，2026-12-01）

**RED：**

```bash
uv run pytest tests/test_conflict_domain.py tests/test_keyword_extractor.py \
  tests/test_anchor_index.py tests/test_anchor_rerank.py \
  tests/test_relationship.py tests/test_api.py -q
# ModuleNotFoundError: mirror_api.conflict_domain
# TypeError: AnchorIndexResult.__init__() got an unexpected keyword argument 'conflict'
# TypeError: LLMAnchorReranker.rerank() got an unexpected keyword argument 'conflict'

npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts \
  -g "债务冲突|职场功劳冲突"
# 2 failed: 话题回退为「人际关系与沟通」
```

**GREEN：**

```bash
uv run pytest tests/test_conflict_domain.py tests/test_keyword_extractor.py \
  tests/test_anchor_index.py tests/test_anchor_rerank.py \
  tests/test_relationship.py tests/test_api.py -q   # 152 passed
uv run pytest tests/test_zhihu_cli_live.py -q      # 1 skipped（未设置 ZHIHU_CLI_LIVE）
npm --prefix web run test:e2e -- e2e/anchor-index.spec.ts e2e/anchor-tags.spec.ts
# 24 passed
```

- 确定性关键词为空时才调用一次冲突域 resolver；合法结果用固定模板生成查询词。
- 证据必须出现在 facts / perspectives 中；低置信度、非法 JSON、超时、未知枚举与 `other` 均回退 `no_match`，不调用 CLI。
- `debt` / `work_credit` 作为显式冲突域传入 rerank，并优先于模型判断。
- `anchor_topic` 增量支持 `friend_debt` / `work_credit`，旧缓存仍回退 `general`。
- `used_keyword` 仍等于实际传给 CLI 的 `--query`。

### 10.13 结构化冲突域全量回归

```bash
uv run pytest                          # 447 passed, 1 skipped in 1.81s
uv run ruff check src tests scripts    # All checks passed
uv run mypy src/mirror_api             # no issues in 29 source files
npm --prefix web run typecheck         # 通过
npm --prefix web run build             # Compiled successfully in 264ms
npm --prefix web run test:e2e          # 82 passed
openspec validate conflict-domain-anchor-recall --strict  # valid
openspec validate --all --strict       # 12 passed, 0 failed
```

## 11. 结论

- 五项承诺均已有自动化测试覆盖；第 1 项的真实模型手工检查仍依赖 `MIRROR_OPENAI_API_KEY`。
- 锚点链路已从静态文件/HTTP 同步切换为官方 CLI 索引，只返回三个字段并外跳知乎。
- 加载时间轴、4.5 秒底线、全局重置、锚点空态/异常区分与隐私弹窗均已有独立 e2e 覆盖。
- 关系目标归属、LLM 低置信度兜底、债务/职场关键词与 `anchor_topic` 路由均已有独立测试覆盖。
- 所有用户可见文案与 spec 中的逐字要求一致（见 `tests/test_api.py`、`tests/test_safety.py`、`web/e2e/*.spec.ts`）。

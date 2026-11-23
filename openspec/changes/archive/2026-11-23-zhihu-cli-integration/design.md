# Design: 基于官方 CLI 的锚点索引

## Context

现有运行时锚点路径是：`AnchorRepository` 读取本地 `anchors.json` / `anchor_library.json` → 按场景标签匹配 → `AnchorCard` 携带 `excerpt` → `AnchorDrawer` 展示原文与咨询链接。离线脚本 `scripts/fetch_zhihu_anchors.py` 负责通过 HTTP 拉取并写入扁平 JSON。

新方案彻底移除「本地匹配 + 正文展示 + 应用内 HTTP 抓取」，改为：分析完成 → 提取关键词 → `subprocess` 执行官方 Zhihu CLI → 解析并清洗索引 → 前端只展示索引并外跳。官方 CLI 承担鉴权、网络、限流与平台合规，应用不再持有知乎 HTTP 客户端。

这是 **BREAKING** 变更：`OkResponse.anchors` 被移除，前端锚点面板与类型全部替换；`lived-experience-anchors` 与 `zhihu-content-sync` 两个能力整体退役。

## Goals / Non-Goals

**Goals:**

- 分析完成后用确定性映射提取 1–3 个关键词，只把关键词交给官方 CLI。
- 通过 `subprocess` 执行 CLI，argv 列表 + `shell=False`，3 秒超时，每日调用配额默认 5000。
- 只保留 `author_name`、`question_title`、`answer_url` 三个索引字段，最多 5 条。
- CLI 缺失、非 0 退出、超时、输出不可解析、配额耗尽时静默降级，分析仍返回 200。
- 前端只展示 `@答主昵称`、`《问题标题》` 与前端生成的标签，唯一出口是跳转知乎原帖。
- 空索引时展示固定直搜兜底文案，并打开知乎搜索页。
- 退役静态锚点、授权过滤、原文摘录、咨询出口、离线同步脚本与本地锚点文件。

**Non-Goals:**

- 不实现知乎 HTTP API、OAuth、凭证管理或搜索缓存。
- 不做全文抓取、摘要生成、AI 改写、iframe 嵌入。
- 不做多实例共享配额；MVP 为单进程内存计数。
- 不改变分析流水线三次 LLM 调用、危机短路、结果页三出口、Splash 与 ExitScreen。

## Decisions

### 1. 响应契约：索引替代锚点卡片

`OkResponse`（BREAKING）：

```json
{
  "status": "ok",
  "analysis_id": "an_...",
  "facts": [],
  "perspectives": [],
  "action": {},
  "anchor_keywords": ["冷暴力", "不回消息"],
  "anchor_indexes": [
    {
      "author_name": "林一",
      "question_title": "伴侣冷暴力怎么办",
      "answer_url": "https://www.zhihu.com/question/123/answer/456"
    }
  ],
  "boundary_notice": "这是基于有限信息的推演，不是事实。"
}
```

- 删除 `anchors: list[AnchorMatch]`、`AnchorCard`、`AnchorMatch` 的运行时使用。
- 新增 `AnchorIndex(author_name, question_title, answer_url)`，无其他字段。
- `anchor_keywords` 是后端派生的展示关键词，不是 CLI 原始字段。
- `anchor_indexes` 只含索引，不含任何正文、摘要、发布时间、赞同数或授权状态。

### 2. 关键词提取：确定性、最小暴露

新增 `src/mirror_api/keyword_extractor.py`，从 `Perspective.scene_tags` 与 `Fact.fact` 做固定映射：

| 来源信号 | 关键词 |
| --- | --- |
| 场景标签 `冷暴力` / 文本含「冷暴力」 | `冷暴力` |
| `已读不回` / 文本含「不回消息」 | `不回消息` |
| 场景标签 `长期忽视` | `长期忽视` |
| `争吵后沉默` / 「沟通中断」 | `沟通中断` |
| `边界不清` | `边界` |
| `反复猜疑` | `猜疑` |
| 事实含「职场 / 同事 / 抢功 / 领导」 | `职场冲突` |
| 事实含「父母 / 家人 / 家庭」 | `家庭沟通` |

规则：

- 去重、保持首次出现顺序、最多 3 个。
- 没有命中返回空列表；空列表时 **不执行 CLI**。
- 原始 `facts.fact` / `thoughts` 永不进入 CLI 参数。
- 只使用第一个关键词（主关键词）执行一次 CLI，其余关键词只供前端生成标签，避免一次分析消耗多次配额。

### 3. CLI 执行器

新增 `src/mirror_api/zhihu_cli.py`：

本地 CLI 的实际语法（以 `--help` 为准）：

```text
<可执行文件> search zhihu --query <关键词> --count <数量>
```

配置：

- `ZHIHU_CLI_COMMAND`：可执行文件路径，例如
  `C:\Users\luffy\AppData\Local\ZhihuCLI\current\zhihu-cli.exe`。
  为空时回退到 `zhihu-cli` 并记录警告。
- `ZHIHU_CLI_TIMEOUT_SECONDS`：默认 `3`。
- `ZHIHU_CLI_DAILY_QUOTA`：默认 `5000`。
- `ZHIHU_CLI_LIMIT`：结果数量，范围 1–10，默认 `5`。

执行约束：

- 子命令固定为 `search zhihu`，查询词只能通过 `--query` 传入，不能作为位置参数。
- 结果数量通过 `--count` 传入，构造 argv 前校验 1–10。
- 可执行文件作为一个完整 argv 元素，允许路径含空格；关键词同样作为单个 argv 元素。
- `subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=timeout, check=False)`。
- 不拼接 shell 字符串，不使用管道、重定向或 `eval`。
- CLI 的进程环境沿用当前进程环境；应用不额外注入或读取知乎 Secret。
- 找不到可执行文件（`FileNotFoundError` / `OSError`）视为不可用。

### 4. CLI 输出解析与清洗

CLI 的 stdout 约定为 JSON；兼容以下顶层形态：

- 数组：`[{...}, ...]`
- 对象：`items` / `data` / `results` / `answers` 任一数组

字段读取（容忍大小写与嵌套差异）：

| 目标字段 | 可接受来源 |
| --- | --- |
| `author_name` | `author_name`、`Author.Name`、`author.name`、`author` |
| `question_title` | `question_title`、`Title`、`title`、`question.title` |
| `answer_url` | `answer_url`、`Url`、`url`、`link` |

清洗规则（唯一允许接触原始输出的位置）：

- `author_name` 与 `question_title`：转字符串、`strip()`、移除 HTML 标签、压缩空白；作者截断 64 字符，标题截断 200 字符。
- `answer_url`：必须匹配 `^https?://`，且主机名以 `zhihu.com` 结尾；否则跳过该条目。
- 缺少作者、标题或链接的条目直接跳过。
- 最多保留 5 条。
- **丢弃** `Content`、`Summary`、`Excerpt`、HTML 正文及任何其他字段，不写入响应、日志、缓存或磁盘。
- stdout/stderr 只在解析期间存在于内存，解析完成后丢弃；日志只记录返回码、超时、条目数与错误类别，不记录关键词、stdout、stderr 或正文。

若 stdout 不是合法 JSON，或顶层没有可识别数组，视为「输出不可解析」：记录警告，返回空索引。

### 5. 每日配额

新增 `DailyQuota`（`threading.Lock` 保护）：

- 上限来自 `ZHIHU_CLI_DAILY_QUOTA`，默认 5000。
- 以 UTC 日期为键；日期变化时计数归零。
- 每次**实际发起** CLI 前占用一次；占用失败则不执行 CLI。
- 超时、非 0 退出、解析失败同样计入消耗（上游已被调用）。
- 单进程内存计数；多 worker 各自计数，实际总量可能超过配置值。MVP 文档明确说明，后续可替换为共享存储。

### 6. 分析流程接线与静默降级

新增 `AnchorIndexService`：

```python
def build(facts, perspectives) -> tuple[list[str], list[AnchorIndex]]:
    keywords = extract_keywords(facts, perspectives)
    if not keywords:
        return [], []
    if not quota.try_acquire():
        return keywords, []
    try:
        raw = cli.search(keywords[0], limit=5)
        return keywords, sanitize(raw)
    except Exception:
        logger.warning("zhihu cli anchor search unavailable")
        return keywords, []
```

- 服务在分析响应组装阶段调用，位于主分析完成之后。
- 任何异常都被服务吸收；API 仍返回 200，其他字段不受影响。
- 缺少 CLI、非 0 退出、超时、配额耗尽、输出不可解析都不向上抛出。
- 不在请求路径中直接向 `developer.zhihu.com` 发起 HTTP 请求。

### 7. 前端类型与结果页

- `web/lib/types.ts`：删除 `AnchorCard` / `AnchorMatch`；新增 `AnchorIndex`；`OkResponse` 增加 `anchor_keywords: string[]` 与 `anchor_indexes: AnchorIndex[]`。
- `web/components/AnalysisResult.tsx`：
  - 移除按视角匹配锚点的逻辑与 `AnchorTrigger` / `AnchorDrawer` 用法。
  - `anchor_indexes.length > 0` 时显示入口「有人走过类似的路」，点击打开 `AnchorIndexPanel`。
  - `anchor_indexes.length === 0` 时直接显示空态直搜文案。
- 不做按视角一对一映射；索引是整份分析的统一入口。

### 8. 索引面板

新增 `web/components/AnchorIndexPanel.tsx`：

- 标题：「有人走过类似的路」。
- 每张卡片显示：
  - `@作者昵称`
  - `《问题标题》`（使用中文书名号）
  - 前端生成的场景标签（可多个）
- 不显示 `Summary`、`Content`、原文、发布时间、赞同数、授权状态或咨询入口。
- 每张卡片唯一按钮：「去知乎看看完整经历」。
- 点击：`window.open(answer_url, '_blank', 'noopener,noreferrer')`。
- 面板本身不加载、不嵌入、不代理任何知乎内容。
- 打开时可用 Escape 或遮罩关闭；无文本输入控件。

UI 测试标识：

- 入口：`data-testid="anchor-index-trigger"`
- 面板：`data-testid="anchor-index-panel"`，`role="dialog"`、`aria-modal="true"`
- 卡片：`data-testid="anchor-index-card-{index}"`
- 作者：`data-testid="anchor-index-author"`
- 标题：`data-testid="anchor-index-title"`
- 标签：`data-testid="anchor-index-tags"`
- 出口：`data-testid="anchor-index-open"`
- 空态：`data-testid="anchor-index-fallback"`

### 9. 前端标签生成

新增 `web/lib/anchorTags.ts`，只依赖 `anchor_keywords`：

| 关键词 | 展示标签 |
| --- | --- |
| 冷暴力 | 冷暴力 · 沟通中断 |
| 不回消息 | 回应缺失 · 沟通中断 |
| 职场冲突 | 职场冲突 · 边界 |
| 家庭沟通 | 家庭沟通 · 边界 |
| 长期忽视 | 长期忽视 · 回应缺失 |
| 沟通中断 | 沟通中断 |
| 边界 | 边界 · 沟通 |
| 猜疑 | 猜疑 · 安全感 |
| 其他 | 关系困境 · 沟通 |

去重、最多 3 个。标签绝不来自 CLI 的 `Title` 或 `Summary`，也不来自问题标题。

### 10. 空态与直搜

- 固定文案：`暂时没有找到完全匹配的经历。[去知乎直接搜索‘{keyword}’]`
- `{keyword}` 取 `anchor_keywords[0]`；若为空，使用安全默认值 `关系沟通`。
- 方括号部分渲染为可点击入口，整句保持连续。
- 点击：`window.open('https://www.zhihu.com/search?type=content&q=' + encodeURIComponent(keyword), '_blank', 'noopener,noreferrer')`。
- 不展示伪造锚点，不展示空面板。

### 11. 退役旧路径

- 删除/停用运行时 `AnchorRepository`、`match_anchors`、`to_card`、`AnchorDrawer`、`AnchorTrigger`。
- 应用启动不再读取 `MIRROR_ANCHOR_DATA_PATH` 或任何本地锚点文件。
- `src/mirror_api/data/anchors.json`、`tests/fixtures/anchors_licensed.json`、`tests/fixtures/zhihu_anchor_library.json` 退出运行时；保留作历史参考或删除。
- 删除 `scripts/fetch_zhihu_anchors.py`、相关测试与仅该脚本使用的 `requests` 依赖，停止维护旧 HTTP 同步路径。
- `.env.example` 移除 `MIRROR_ANCHOR_DATA_PATH`、`ZHIHU_ACCESS_SECRET`、`ZHIHU_QUESTION_ID`、`ZHIHU_QUESTION_URL`，增加 `ZHIHU_CLI_COMMAND`、`ZHIHU_CLI_TIMEOUT_SECONDS`、`ZHIHU_CLI_DAILY_QUOTA`、`ZHIHU_CLI_LIMIT`。
  注意：当前工作区 `.env.example` 有用户未提交修改，实施时先审阅再改，避免覆盖用户内容。

## Risks / Trade-offs

- [CLI 安装与语法因环境而异] → 命令模板可配置；默认仅作为约定，实施前用真实 CLI `--help` 校准。
- [CLI 输出不是稳定 JSON] → 解析器兼容常见顶层形态；无法解析时静默降级，不阻塞分析。
- [子进程带来注入风险] → 永远 `shell=False` + argv 列表，关键词作为单元素传入。
- [搜索增加分析延迟] → 3 秒超时，超时返回空索引。
- [多 worker 配额不共享] → 文档标注单实例；后续可换共享计数。
- [CLI 输出可能含隐私或正文] → 只在内存中解析，立即丢弃长文本；日志不记录 stdout/stderr 与关键词。
- [旧测试与夹具大量失效] → 明确 BREAKING，集中替换并跑全量回归。
- [空关键词时直搜无词] → 使用默认 `关系沟通`，并在前端测试中固定该行为。

## Migration Plan

1. 先改响应契约、关键词提取、CLI 执行器、配额与清洗，全部用 fake CLI 测试。
2. 接入分析服务；任何失败都返回空索引，保持 200。
3. 替换前端类型、标签、面板与空态；移除旧锚点组件用法。
4. 移除运行时本地锚点加载与旧配置；标记离线脚本 deprecated。
5. 更新 README、`.env.example`、`docs/` 与验证记录。
6. 回滚：恢复 `OkResponse.anchors` 与本地锚点加载；新字段可忽略。纯读路径，无数据迁移。

## Open Questions

- 搜索语法已按本地 `zhihu-cli --help` 校准为 `search zhihu --query <关键词> --count <数量>`；CLI 的具体 JSON 字段名仍以容错解析吸收差异，不改变对外契约。

# Design: 知乎官方 API 真实数据接入与鉴权

## Context

见 `proposal.md`。当前锚点链路是：`src/mirror_api/data/anchors.json` → `AnchorRepository` → `AnchorCard` → `AnchorDrawer`。所有条目必须是 `licensed` 才会展示，数据由人工维护。

本次不改变运行时架构：FastAPI 仍然只读本地 JSON，知乎 API 只出现在开发者显式运行的离线脚本里。新增的是「本地同步 → 扁平 JSON → 适配为现有锚点卡片」这一段。

## Goals / Non-Goals

**Goals:**

- 凭证只来自 `ZHIHU_ACCESS_SECRET`，缺失时在发起网络请求前失败。
- 用真实 API 响应生成可被现有前端消费的扁平锚点文件。
- 429/403/网络异常时保留旧文件，Demo 不中断。
- 人工覆盖咨询状态与授权状态后，前端能展示 `_blank` 咨询链接。
- 未授权数据默认 `pending`，绝不因「来自官方 API」而自动获得展示资格。

**Non-Goals:**

- 不在 FastAPI 请求路径中实时调用知乎 API。
- 不做 OAuth、刷新令牌或多用户授权。
- 不做锚点 CMS、自动打标签或自动判定授权。
- 不把真实抓取内容提交到仓库。
- 不改动现有分析流水线、危机短路与三出口。

## Decisions

### 1. 离线脚本，不进入运行时

脚本路径：`scripts/fetch_zhihu_anchors.py`，由开发者手动执行。FastAPI 不导入该脚本，也不持有知乎凭证。

**备选方案：** 在 FastAPI 启动时自动拉取。放弃原因：会把外部 API 的可用性、限额和隐私风险带进请求路径，也违反「运行时只读静态文件」的既有约束。

### 2. 鉴权：先检查，再联网

脚本启动时按以下顺序执行：

1. 读取 `ZHIHU_ACCESS_SECRET`（优先真实环境变量，缺失时回退读取仓库根目录 `.env`）。
2. 为空 → 向 stderr 输出 `[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。`，`sys.exit(2)`，**不创建 HTTP 会话**。
3. 解析目标：至少提供 `--question-id` / `--question-url` / `--keyword` 之一；`--keyword` 与另外两者互斥，`--question-id` 与 `--question-url` 可并存并优先 ID。全部缺失或 `--keyword` 与其他模式混用时输出明确错误并以非零状态退出，不发起请求。
4. 使用 `requests.get`，请求头包含 `Authorization: Bearer <secret>` 与 `X-Request-Timestamp: <秒级 UNIX 时间戳>`，查询参数固定包含 `Limit=5`，并按目标附加 `QuestionId=<id>` 或 `QuestionUrl=<url>`（由 `requests` 负责 URL 编码）。`--insecure` 仅用于本地测试，传入 `verify=False`；默认 `verify=True`。

固定 URL 为 `https://developer.zhihu.com/api/v1/content/question_answers`；不提供环境变量覆盖，避免误连非官方端点。

**为什么用 `requests`：** 用户明确指定；脚本是独立离线工具，测试通过 monkeypatch `requests.get` 断言 Header、参数与 `verify`。

### 3. 响应解析与清洗

- 读取 `payload["Data"]`；不存在时读取 `payload["Items"]`；仍不存在视为空列表。
- 取前 3 条。
- 字段映射：
  - `author_name` ← `Author.Name`
  - `post_url` ← `Url`
  - `content` ← `Content`，使用正则 `<[^>]+>` 去除 HTML 标签，截取前 300 个字符。
- 固定写入 `is_consult_open: false`、`consult_url: ""`。
- 不写入 `license_status`，让加载层默认 `pending`；脚本 MUST NOT 声称授权。

### 3.1 关键词搜索与多 Question ID 聚合

`zhihu_search(keyword, count=5)` 调用 `GET https://developer.zhihu.com/api/v1/content/zhihu_search`，Bearer 鉴权，查询参数 `Query=<keyword>` 与 `Count=5`。从 `Items[].Url` 中用 `re.search(r"question/(\d+)/answer", url)` 提取 ID，按首次出现去重，最多返回 3 个。

这是“从用户困境动态发现真实参照”的机制：关键词来自用户当前的关系困境，搜索只用于发现候选问题；最终仍只拉取回答摘要，且不把搜索结果直接当作已授权内容。

`--keyword` 模式下：

- `--keyword` 与 `--question-id`、`--question-url` 互斥；后两者可并存并优先 ID。
- 对每个发现的 ID 调用 `question_answers`，参数为 `QuestionUrl=https://www.zhihu.com/question/<id>` 与 `Limit=5`。
- 合并回答并按 `post_url` 去重，只保留前 3 条。
- 单个 ID 拉取失败时继续下一个；全部失败保留旧文件并打印兜底警告。
- 搜索本身返回 401/403 时复用「API Key 无效或额度耗尽」，429 复用额度警告。
- 搜索失败（空结果、URL 解析失败、401/403/429、网络异常）且 `ZHIHU_QUESTION_ID` 已配置时，打印回退警告并调用 `fetch` 直接拉取该 ID；未配置时保留旧文件。整个回退过程仍不覆盖旧文件，只有成功拿到回答才原子写入。

### 4. 原子写入与失败保护

- 成功时写 `data/anchor_library.json.tmp`，`os.replace` 到目标路径，并打印「生成成功」。
- 401/403：打印 `API Key 无效或额度耗尽`，退出码 0，不触碰目标文件。
- 429：打印 `[警告] API 调用受限，请检查额度。将使用本地已有的数据文件。`，退出码 0，不触碰目标文件。
- SSL 校验失败：打印提示并说明本地测试可加 `--insecure`；网络错误/超时/其他非 2xx：打印 `[警告] 无法获取知乎数据，将使用本地已有的数据文件。`，退出码 0，不触碰目标文件。
- 解析得到 0 条：视为无可写入数据，保留旧文件并打印警告。
- 关键词模式：搜索接口的 401/403、429、网络错误与空结果复用上述提示；单个 Question ID 拉取失败继续下一个，全部失败时保留旧文件。
- `data/` 目录按需创建；生成文件加入 `.gitignore`，测试使用 `tests/fixtures/zhihu_anchor_library.json` 的虚构数据。

### 5. 扁平数据适配与授权门禁

`AnchorRepository.from_file` 自动识别两种格式：

- 现有格式：包含 `excerpt` / `author` / `source_url`。
- 扁平同步格式：包含 `author_name` / `post_url` / `content`。

扁平格式转换：

| 扁平字段 | 锚点字段 | 默认值 |
| --- | --- | --- |
| `content` | `excerpt` | 必填 |
| `author_name` | `author` | 必填 |
| `post_url` | `source_url` | 必填 |
| `is_consult_open` | `consultation_open` + `is_consult_open` | `false`（两个字段保持同步） |
| `consult_url` | `consult_url` | `""` |
| 缺失 | `id` | `zhihu-{序号}` |
| 缺失 | `published_at` | 同步当天 |
| 缺失 | `upvotes` | `0` |
| 缺失 | `license_status` | `pending` |
| 缺失 | `scene_tags` | `[]` |
| 缺失 | `reviewed_at` | 同步当天 |

**授权门禁：** `pending`/`unlicensed` 永不返回；人工把 `license_status` 改为 `licensed` 后才可能展示。自动抓取不等于授权。

### 6. 加载失败回退

`create_app` 加载锚点仓库时：

1. 尝试 `settings.anchor_data_path`；
2. `OSError`、`JSONDecodeError`、Pydantic 校验失败 → 回退到内置 `src/mirror_api/data/anchors.json`；
3. 内置文件也失败 → 使用空仓库（`AnchorRepository.empty()`），不阻止应用启动，不输出用户内容。

日志只记录路径与异常类型，不记录原文。

### 7. 前端咨询链接

`AnchorCard` 增加可选 `is_consult_open` 与 `consult_url`。前端优先读取 `is_consult_open`，缺失时回退 `consultation_open`。

`AnchorDrawer` 的两个出口：

- 「去原帖看看」：始终存在的按钮，点击执行 `window.open(source_url, "_blank", "noopener,noreferrer")`。
- 咨询按钮：
  - `is_consult_open === false` 或 `consult_url` 为空 → 置灰不可点击的「暂未开放咨询」，下方显示「你可以去原帖评论区参与讨论，或直接在知乎发起提问。」；
  - `is_consult_open === true && consult_url` 非空 → 高亮按钮「向 @<author> 提问」，点击执行 `window.open(consult_url, "_blank", "noopener,noreferrer")`。

不增加第三个出口，不打开 AI 对话。

### 8. 人工覆盖流程

开发者拉取后编辑 `data/anchor_library.json`：

```json
{
  "author_name": "示例作者",
  "post_url": "https://www.zhihu.com/question/.../answer/...",
  "content": "已清洗的原文片段",
  "is_consult_open": true,
  "consult_url": "https://www.zhihu.com/consult/...",
  "license_status": "licensed",
  "scene_tags": ["冷暴力"]
}
```

缺 `license_status` 或 `scene_tags` 时，数据不会展示或不会命中视角；这是有意的门禁，不是 bug。

## Risks / Trade-offs

- [知乎 API 实际方法/参数与示例 URL 不完全一致] → 默认使用 `QuestionId`（优先）或 `QuestionUrl`，并固定 `Limit=5`；首次接入时以控制台文档为准调整，不影响前端契约。
- [真实抓取内容涉及授权与隐私] → 默认 `pending`、生成文件 gitignore、不提交真实内容；只有人工确认后才 `licensed`。
- [HTML 清洗不完美] → 正则去标签并截断 300 字；失败时保留有限长度，避免上下文超载。
- [搜索返回的 URL 格式不稳定] → 正则不匹配时返回空列表，由调用方回退到本地数据，不编造 Question ID。
- [多个 Question ID 增加请求次数] → 最多 3 个 ID、按顺序请求、拿到 3 条回答即停止；单个失败不阻塞其余 ID。
- [回退掩盖配置错误] → 启动日志记录加载失败的类型与路径；测试覆盖回退路径。
- [固定 300 字截断可能切断语义] → 明确截断规则，避免上下文超载；如需完整语义应在后续版本单独设计。
- [文档与真实 API 漂移] → `docs/zhihu-api.md` 记录复核日期、端点与搜索参数，后续变更需更新。

## Migration Plan

1. 新增脚本、夹具与测试，不触碰现有 `anchors.json`。
2. 扩展锚点模型与加载器，旧数据与旧夹具保持兼容。
3. 前端增加 `consult_url` 可选字段与链接分支；旧数据 `consult_url` 为空时行为不变。
4. 文档与 `.env.example` 更新。
5. 回滚：删除脚本与 `data/anchor_library.json`，把 `MIRROR_ANCHOR_DATA_PATH` 指回内置文件即可；无数据迁移。

## Open Questions

无阻塞问题。默认请求方法为 `GET`；若知乎控制台要求 `POST` 或额外参数，按 `docs/zhihu-api.md` 的复核记录调整，不影响 spec 契约。

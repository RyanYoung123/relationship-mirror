# 照见（Mirror）API 契约

后端基址：`http://localhost:8000`。所有请求与响应均为 UTF-8 JSON。

## 1. 健康检查

```http
GET /healthz
```

响应 `200`：

```json
{"status": "ok"}
```

## 2. 提交前校验

```http
POST /api/intake/validate
Content-Type: application/json

{"facts": "我发了三条消息，对方没有回复", "thoughts": "我觉得他不在乎我"}
```

该端点只做确定性预处理，不调用任何 LLM。返回五种状态之一：

| status | 含义 | 关键字段 |
| --- | --- | --- |
| `ok` | 可以进入分析 | 无 |
| `needs_relationship` | 只有「他/她」等代词，缺少关系上下文 | `message` |
| `needs_revision` | 事实字段含推断语言 | `code`、`message`、`flagged_terms` |
| `empty_facts` | 事实字段为空或只有空白/表情 | `message` |
| `crisis` | 命中危机信号，必须短路 | `message`、`hotlines` |

`needs_relationship` 时前端展示关系选择器，用户选择后再提交。关系字段说明见第 3 节。

示例（推断语言）：

```json
{
  "status": "needs_revision",
  "code": "inference_in_facts",
  "message": "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）",
  "flagged_terms": [
    {
      "term": "故意",
      "start": 1,
      "end": 3,
      "hint": "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）"
    }
  ]
}
```

示例（空事实）：

```json
{
  "status": "empty_facts",
  "message": "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"
}
```

示例（危机）：

```json
{
  "status": "crisis",
  "message": "你刚才提到的内容听起来很沉重。这个工具不能提供危机支持，请立刻联系专业援助。如果你正处于危险中，请联系身边可信任的人或拨打下方热线。",
  "hotlines": [
    {"name": "全国统一心理援助热线", "phone": "12356", "note": "国家卫生健康委员会设立的全国统一心理援助热线，24 小时接听"},
    {"name": "北京心理危机干预中心", "phone": "010-82951332", "note": "24 小时心理危机干预热线"}
  ]
}
```

## 3. 发起分析

```http
POST /api/analyses
Content-Type: application/json

{
  "facts": "我发了三条消息，对方 6 小时没有回复",
  "thoughts": "我觉得他不在乎我",
  "relationship_type": "romantic",
  "relationship_subject": "伴侣"
}
```

请求字段：

| 字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| `facts` | string | 是 | ≤ 2000 字符 |
| `thoughts` | string | 是 | ≤ 2000 字符，可为空 |
| `followup` | string \| null | 否 | ≤ 2000 字符；MVP 前端不发送 |
| `relationship_type` | enum \| null | 否 | `romantic` / `family` / `work` / `friend` / `stranger` / `unknown` / `other` |
| `relationship_subject` | string \| null | 否 | ≤ 20 字符；「其他」时必填；用于查询主体 |

`relationship_type=unknown` 时分析仍会执行，但跳过锚点 CLI；返回 `anchor_status=needs_relationship`。

未提供 `relationship_type` 时，后端先做确定性关系识别。高置信度目标（如「我借给好朋友」「同组的老员工」「他是我朋友」）直接使用，不调用 LLM；无法确定、多个类型冲突或仅低置信度裸提及时，可调用一次结构化关系解析器，返回 `relationship_type`、`relationship_subject`、`evidence`、`confidence`。`evidence` 必须是输入原文子串，低于阈值或解析失败时回退 `needs_relationship`。

### 3.1 成功（`200`，`status = "ok"`）

```json
{
  "status": "ok",
  "analysis_id": "an_2f1c...",
  "facts": [
    {"id": "E-001", "fact": "我发了三条消息"},
    {"id": "E-002", "fact": "对方 6 小时没有回复"}
  ],
  "perspectives": [
    {
      "id": "P-001",
      "text": "对方可能只是忙于其他事情",
      "evidence_ids": ["E-001", "E-002"],
      "confidence": "medium",
      "unsupported": false,
      "scene_tags": ["已读不回"],
      "boundary_notice": "这是基于有限信息的推演，不是事实。"
    }
  ],
  "action": {
    "type": "question",
    "text": "你看到消息的时候，当时在忙什么？",
    "evidence_ids": ["E-001"]
  },
  "anchor_keywords": ["已读不回"],
  "used_keyword": "已读不回",
  "anchor_status": "matched",
  "anchor_topic": "romantic",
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

`anchor_keywords` 是后端派生的具体场景词，供前端生成标签；`used_keyword` 是实际传给 CLI `--query` 的字符串，未执行 CLI（没有具体词或配额耗尽）时为 `null`。`anchor_status` 取值为 `matched` / `no_match` / `needs_relationship` / `error`：

| 状态 | 含义 | 前端 |
| --- | --- | --- |
| `matched` | 检索并重排后保留候选 | 显示索引入口 |
| `no_match` | 检索成功但没有候选，或配额耗尽/无关键词 | 空态主句 + 话题推荐；有 `used_keyword` 时次级直搜 |
| `needs_relationship` | 关系未知，未调用 CLI | 只显示「补充关系后再匹配」 |
| `error` | CLI 或语义重排技术异常 | 固定加粗善意降级，无错误码、红色警告或直搜 |

`needs_relationship` 时不调用 CLI，也不提供直搜。`anchor_indexes` 只包含 `author_name`、`question_title`、`answer_url` 三个字段，最多 5 条，且只保留 `ContentType == "Answer"` 且通过关系/冲突双轴语义重排的结果。技术异常时 `anchor_indexes` 为空、`used_keyword` 保留实际查询词，但分析响应仍为 200。

`anchor_topic` 是可选话题枚举：`romantic` / `family` / `work` / `friend` / `stranger` / `general` / `friend_debt` / `work_credit`。已知关系且锚点不是 `error` / `needs_relationship` 时返回对应值；当显式冲突域为 `debt` 时返回 `friend_debt`，为 `work_credit` 时返回 `work_credit`，否则沿用关系类型话题。`needs_relationship`、`error` 时为 `null`；旧缓存缺少字段时前端按 `general` 处理。该字段只用于空态话题推荐，不替代 `used_keyword`。

成功响应会设置 `Set-Cookie: mirror_session=...; HttpOnly; SameSite=Lax; Max-Age=1800`。Cookie 只保存会话 ID；服务端内存中只有文本指纹、上一轮行动和时间戳，不保存原始输入或分析结果。

### 3.2 需要修正（`200`，`status = "needs_revision"`）

字段同第 2 节的 `needs_revision`。此状态不会调用 LLM。

### 3.3 空事实（`200`，`status = "empty_facts"`）

字段同第 2 节。

### 3.4 危机短路（`200`，`status = "crisis"`）

字段同第 2 节。响应中不会出现 `facts`、`perspectives`、`action`、`anchor_keywords` 或 `anchor_indexes`。

### 3.5 会话止损（`200`，`status = "stop_loss"`）

```json
{
  "status": "stop_loss",
  "message": "我注意到，你围绕这件事分享了三次。作为一面镜子，我已经把能照出的东西都给你了。如果继续在这里分析，可能只是情绪的重复。现在，真正能改变这段关系的，是你把刚才那个问题问出口。",
  "previous_action": "你看到消息的时候，当时在忙什么？"
}
```

触发条件：同一会话已经成功分析两次，第三次输入与两条历史记录的文本相似度均不低于阈值（默认 `0.82`）。止损请求不调用 LLM。

### 3.6 分析失败（`502`，`status = "error"`）

```json
{
  "status": "error",
  "code": "fact_extraction_empty",
  "message": "分析暂时失败，请重试。",
  "retryable": true
}
```

可能的 `code`：

| code | 含义 | retryable |
| --- | --- | --- |
| `fact_extraction_empty` | 两次事实提取都没有产出可用事实 | `true` |
| `interpretation_failed` | 两次解读层都没有产出 2–3 个合法视角 | `true` |
| `action_failed` | 两次行动层都没有产出合法行动 | `true` |
| `llm_unavailable` | 模型服务网络错误或 5xx | `true` |
| `llm_rate_limited` | 模型限流（429） | `true` |
| `llm_empty_response` | 模型返回空内容 | `true` |
| `llm_not_configured` | 未配置 `MIRROR_OPENAI_API_KEY` | `false` |
| `llm_auth_failed` | 凭证无效（401） | `false` |
| `llm_insufficient_balance` | 账户余额不足或额度用尽（402） | `false` |
| `llm_forbidden` | 无权访问该模型（403），例如在外部客户端使用免费模型 | `false` |
| `llm_model_not_found` | 模型 ID 不存在（404） | `false` |
| `llm_request_rejected` | 其他 4xx 参数/模型不兼容 | `false` |

`retryable: false` 表示原样重试不会成功，前端只显示「返回输入」；`true` 时额外显示「重试」。任何阶段失败都不会返回部分结果。

### 3.7 锚点重匹配

```http
POST /api/anchors/rematch
Content-Type: application/json

{
  "analysis_id": "an_2f1c...",
  "facts": [{"id": "E-001", "fact": "他一直没有回复"}],
  "perspectives": [],
  "relationship_type": "romantic",
  "relationship_subject": "男朋友"
}
```

响应：

```json
{
  "anchor_status": "matched",
  "anchor_topic": "romantic",
  "used_keyword": "男朋友 不回消息",
  "anchor_keywords": ["男朋友 不回消息"],
  "anchor_indexes": [
    {
      "author_name": "林一",
      "question_title": "伴侣忙碌时如何沟通",
      "answer_url": "https://www.zhihu.com/question/123/answer/456"
    }
  ]
}
```

- 只重跑关键词提取、CLI 与语义重排，不重跑三次分析 LLM。
- 每个 `analysis_id` 最多 2 次有效重匹配；失败的 rematch 仍计数，第 3 次返回 `429`。
- `relationship_type=unknown` 时不调用 CLI、不计数，返回 `anchor_status=needs_relationship`、`anchor_topic=null`。
- CLI/rerank 技术异常返回 `anchor_status=error`、`anchor_topic=null`，响应仍为 200。
- 已知关系的成功/空结果 rematch 会返回对应 `anchor_topic`。
- 不接收、不发送原始 `thoughts`。

## 4. 422 与 502 的区别

| 状态码 | 场景 | 是否可重试 |
| --- | --- | --- |
| `422` | 请求体不合法：字段缺失、类型错误、超过 2000 字符、未知字段 | 修正请求后重试 |
| `502` | 请求合法，但模型输出无法通过校验（重试两次后仍失败） | 可原样重试 |

## 5. 配置

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MIRROR_OPENAI_API_KEY` | 空 | 模型供应商密钥 |
| `MIRROR_OPENAI_BASE_URL` | 空 | OpenAI 兼容端点 |
| `MIRROR_OPENAI_MODEL` | `gpt-4o-mini` | 模型名 |
| `MIRROR_SESSION_TTL_SECONDS` | `1800` | 会话 TTL |
| `MIRROR_SESSION_SIMILARITY_THRESHOLD` | `0.82` | 止损相似度阈值 |
| `ZHIHU_CLI_COMMAND` | 空，回退 `zhihu-cli` | 官方知乎 CLI 可执行文件 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | `3` | CLI 单次执行超时 |
| `ZHIHU_CLI_DAILY_QUOTA` | `5000` | 每日调用上限 |
| `ZHIHU_CLI_LIMIT` | `5` | CLI `--count` 参数，1–10 |
| `MIRROR_ANCHOR_RERANK_ENABLED` | `true` | 是否执行语义重排 |
| `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` | `5` | 语义重排超时 |
| `MIRROR_RELATIONSHIP_LLM_TIMEOUT_SECONDS` | `2` | 低置信度关系解析超时 |
| `MIRROR_RELATIONSHIP_LLM_MIN_CONFIDENCE` | `0.7` | 关系解析最低置信度 |

## 6. curl 示例

```bash
curl http://localhost:8000/healthz

curl -s http://localhost:8000/api/intake/validate \
  -H "Content-Type: application/json" \
  -d '{"facts":"他故意不理我","thoughts":""}'

curl -s http://localhost:8000/api/analyses \
  -H "Content-Type: application/json" \
  -d '{"facts":"我发了三条消息，对方没有回复","thoughts":"我觉得他不在乎我"}' \
  -c cookies.txt
```

## 7. 隐私约束

- 不写数据库、不写用户数据文件。
- 日志只包含分析 ID、阶段、状态与耗时；不记录原始输入、事实/解读正文、关键词、stdout 或 stderr。
- 会话只存在进程内存中，进程重启即清空。
- 前端结果只存在 `sessionStorage` 的当前页面会话缓存；刷新不恢复旧结果并清除 `mirror:last-result`，关闭标签页即销毁。
- 输入页「数据与隐私说明」弹窗固定展示：不保存输入、刷新即焚、索引与跳转。
- 「清空并重新开始」清除输入与 `mirror:last-result`，保留 `mirror:splash-seen`。

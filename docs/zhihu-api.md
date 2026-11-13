# 知乎开放平台锚点同步

`scripts/fetch_zhihu_anchors.py` 是一条**离线**数据链路：开发者在本地显式运行，从知乎开放平台拉取回答并生成 `data/anchor_library.json`。FastAPI 运行时从不调用知乎 API，只读取本地 JSON。

## 1. 环境变量

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `ZHIHU_ACCESS_SECRET` | 是 | 知乎 Access Secret；只从环境变量或 `.env` 读取，**不要提交真实值** |
| `ZHIHU_QUESTION_ID` | 否 | 指定问题 ID；关键词搜索失败时作为兜底 |
| `ZHIHU_QUESTION_URL` | 否 | 指定问题链接；与 `ZHIHU_QUESTION_ID` 同时存在时优先 ID |

`.env.example` 中的 `your_zhihu_access_secret_here` 与 `123456789` 都是占位符，使用前必须替换。

## 2. 运行模式

### 2.1 关键词搜索（动态发现）

```bash
python scripts/fetch_zhihu_anchors.py --keyword "冷暴力"
```

流程：

1. `GET https://developer.zhihu.com/api/v1/content/zhihu_search`，参数 `Query=<关键词>`、`Count=5`；
2. 从 `Items[].Url` 用正则 `question/(\d+)/answer` 提取 Question ID；
3. 去重、保持首次出现顺序、最多 3 个；
4. 逐个调用 `question_answers?QuestionUrl=https://www.zhihu.com/question/<id>`；
5. 按 `post_url` 去重，聚合前 3 条回答。

这是“从用户困境动态发现真实参照”的机制：关键词来自用户当前的关系困境，搜索只用于发现候选问题，最终仍只拉取回答摘要，不把搜索结果直接当作已授权内容。

### 2.2 指定问题 ID

```bash
python scripts/fetch_zhihu_anchors.py --question-id 123456789
```

也支持 `--question-url "https://www.zhihu.com/question/..."`。`--keyword` 与 `--question-id` / `--question-url` 互斥；后两者同时存在时优先 ID。

## 3. 请求细节

- 默认问题回答端点：`https://developer.zhihu.com/api/v1/content/question_answers`
- 搜索端点：`https://developer.zhihu.com/api/v1/content/zhihu_search`
- Header：
  - `Authorization: Bearer <ZHIHU_ACCESS_SECRET>`
  - `X-Request-Timestamp: <秒级 UNIX 时间戳>`
- 参数：
  - 回答：`QuestionId` 或 `QuestionUrl`，以及 `Limit=5`
  - 搜索：`Query` 与 `Count=5`
- `--insecure`：仅本地测试时关闭 SSL 校验（`verify=False`）。

## 4. 输出

成功写入 `data/anchor_library.json`，并打印「生成成功」。每条记录：

```json
{
  "author_name": "作者名",
  "post_url": "https://www.zhihu.com/question/.../answer/...",
  "content": "去除 HTML 标签后截取前 300 字",
  "is_consult_open": false,
  "consult_url": ""
}
```

- `content` 使用正则去除 HTML 标签并截取前 300 个字符。
- `is_consult_open` 与 `consult_url` 默认 `false` / 空字符串。
- 脚本不写入 `license_status`，加载时默认 `pending`，因此不会展示。

生成文件已加入 `.gitignore`，不要提交真实抓取内容。

## 5. 错误与兜底

| 场景 | 行为 |
| --- | --- |
| 缺少 `ZHIHU_ACCESS_SECRET` | 输出 `[错误] 缺失 ZHIHU_ACCESS_SECRET 环境变量，无法请求知乎 API。`，退出码 2，不发请求 |
| 缺少目标 | 输出目标缺失错误，退出码 2，不发请求 |
| 401 / 403 | 打印 `API Key 无效或额度耗尽`，不覆盖旧文件 |
| 429 | 打印额度警告，不覆盖旧文件 |
| 搜索为空 / URL 无法解析 | 若 `ZHIHU_QUESTION_ID` 已配置，打印回退警告并直接拉取；否则保留旧文件 |
| 网络 / SSL 错误 | 保留旧文件；SSL 可临时用 `--insecure` 排查 |

无论哪种失败，都不会覆盖或清空已有的 `data/anchor_library.json`。

## 6. 人工审核与授权

自动抓取不等于授权。要让数据进入演示：

1. 编辑 `data/anchor_library.json`：
   - `license_status: "licensed"`（模型只接受 `licensed` / `unlicensed` / `pending`，**没有 `approved`**）；
   - `scene_tags` 取白名单：`冷暴力`、`已读不回`、`长期忽视`、`争吵后沉默`、`边界不清`、`反复猜疑`；
   - 需要展示咨询时设置 `is_consult_open: true` 与 `consult_url`。
2. 让后端读取同步文件：

```bash
MIRROR_ANCHOR_DATA_PATH=data/anchor_library.json \
  uv run uvicorn --app-dir src mirror_api.main:app --port 8000
```

没有 `scene_tags` 的条目不会命中视角；`pending` / `unlicensed` 条目不会展示。详细授权门槛见 [`anchors.md`](anchors.md)。

## 7. 验证

```bash
uv run pytest tests/test_fetch_zhihu_anchors.py tests/test_anchor_library.py -q
```

真实调用需要有效 Secret；没有凭证时，mock 测试仍可通过，但不会生成真实数据。

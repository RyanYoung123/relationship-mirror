# 知乎锚点同步脚本

`scripts/fetch_zhihu_anchors.py` 是一个**离线**脚本：由开发者手动运行，从知乎开放平台拉取回答并生成 `data/anchor_library.json`。FastAPI 运行时不调用知乎 API，只读取本地 JSON。

## 1. 准备凭证

在仓库根目录的 `.env` 中配置：

```env
ZHIHU_ACCESS_SECRET=你的真实Secret
# 可选：搜索失败时自动回退的问题 ID
ZHIHU_QUESTION_ID=123456789
# 可选：直接指定问题链接
ZHIHU_QUESTION_URL=
```

也可以直接使用进程环境变量。不要把真实 Secret 提交到仓库。

## 2. 运行方式

本项目推荐使用 `uv run python`；如果依赖已安装，直接 `python` 也可以。

### 模式一：关键词搜索

```bash
python scripts/fetch_zhihu_anchors.py --keyword "冷暴力"
```

脚本会：

1. 调用 `GET /api/v1/content/zhihu_search?Query=冷暴力&Count=5`；
2. 从返回的 `Items[].Url` 中用正则 `question/(\d+)/answer` 解析 Question ID；
3. 去重、最多取 3 个；
4. 逐个调用 `question_answers?QuestionUrl=https://www.zhihu.com/question/<id>`；
5. 按 `post_url` 去重，聚合前 3 条回答。

### 模式二：指定问题 ID

```bash
python scripts/fetch_zhihu_anchors.py --question-id 123456789
```

也支持 `--question-url "https://www.zhihu.com/question/..."`。

## 3. 输出

成功后写入：

```text
data/anchor_library.json
```

并打印「生成成功」。扁平记录字段：

```json
{
  "author_name": "作者名",
  "post_url": "https://www.zhihu.com/question/.../answer/...",
  "content": "已去除 HTML 标签、最多 300 字",
  "is_consult_open": false,
  "consult_url": ""
}
```

该文件已加入 `.gitignore`，不会提交真实抓取内容。

## 4. 额度与失败兜底

- 搜索接口返回 401/403：打印「API Key 无效或额度耗尽」，不覆盖旧文件。
- 429：打印额度警告，不覆盖旧文件。
- 搜索为空/URL 无法解析：
  - 若 `ZHIHU_QUESTION_ID` 已配置，打印回退警告并直接拉取该 ID；
  - 未配置则保留旧文件。
- 网络/SSL 异常：保留旧文件；本地证书问题可临时使用 `--insecure`（仅限本地测试）。
- 只要失败，就**不会**覆盖或清空已有的 `data/anchor_library.json`。

## 5. 生成后的人工审核

自动抓取不等于授权。`data/anchor_library.json` 默认没有 `license_status`，加载时会视为 `pending`，不会展示。要用于演示，请手动设置：

```json
{
  "license_status": "licensed",
  "scene_tags": ["冷暴力"],
  "is_consult_open": true,
  "consult_url": "https://www.zhihu.com/people/..."
}
```

注意：

- `license_status` 只接受 `licensed` / `unlicensed` / `pending`，**没有 `approved`**；已授权请用 `licensed`。
- `scene_tags` 只能取：`冷暴力`、`已读不回`、`长期忽视`、`争吵后沉默`、`边界不清`、`反复猜疑`。
- 没有 `scene_tags` 的条目不会命中任何视角；`pending` 条目不会展示。

## 6. 本地演示

让后端读取同步文件：

```bash
MIRROR_ANCHOR_DATA_PATH=data/anchor_library.json \
  uv run uvicorn --app-dir src mirror_api.main:app --port 8000
```

文件缺失或损坏时，应用会自动回退到内置 `src/mirror_api/data/anchors.json`，再失败则使用空锚点库，保证服务仍可启动。

## 7. 验证

```bash
uv run pytest tests/test_fetch_zhihu_anchors.py tests/test_anchor_library.py -q
```

真实 API 调用需要有效的 `ZHIHU_ACCESS_SECRET`；没有凭证时测试仍可通过 mock 完成，但不会生成真实数据。

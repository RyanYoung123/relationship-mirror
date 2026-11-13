# 锚点库：授权状态、来源复核与发布门槛

本文件记录「照见 / Mirror」MVP 静态答主经历锚点的数据清单、授权状态与发布门槛。
锚点在解读层场景标签命中时提供「有人走过类似的路」入口，只有**已授权**的真实经历才可展示。

- **数据文件（生产）**：`src/mirror_api/data/anchors.json`
- **演示数据（测试用）**：`tests/fixtures/anchors_licensed.json`
- **实现位置**：`src/mirror_api/anchors.py`
- **测试位置**：`tests/test_anchors.py`
- **数据复核日期**：`2026-11-11`
- **复核人**：`<待填写：授权审核负责人>`

## 1. 生效规则

1. 运行时只读本地静态 JSON；知乎 API 仅由开发者通过离线脚本 `scripts/fetch_zhihu_anchors.py` 调用，不进入 FastAPI 请求路径。同步与字段清洗说明见 [`zhihu-api.md`](zhihu-api.md)。
2. `AnchorRepository.match()` 只返回 `license_status == "licensed"`、且场景标签与请求有交集的条目。
3. 匹配结果按 `upvotes` 降序，`limit` 默认 1；`match_anchors()` 对每个视角最多产出 1 条 `AnchorMatch`。
4. `to_card()` 拒绝转换任何非 `licensed` 条目（抛出 `LicenseBoundaryError`），作为仓库边界之外的第二道保险。
5. 未授权条目的原文、作者与链接**不得**出现在 API 响应、日志摘要或任何界面中。

## 2. 上线前必须替换生产数据

`src/mirror_api/data/anchors.json` 当前为**演示占位数据**，全部条目状态为 `pending` 或 `unlicensed`，
因此线上不会展示任何锚点。这是刻意为之：在取得答主书面授权之前，**不得**把任何条目标记为 `licensed`。

> **发布门槛**：上线前必须把生产数据逐条替换为已取得书面授权的真实内容，补齐作者、原帖链接、
> 发布时间、赞同数与复核日期，并将对应条目的 `license_status` 改为 `licensed`。
> 未完成替换与复核前，锚点功能在线上保持静默（不展示入口）。

## 3. 生产数据清单（当前：0 条已授权）

| 锚点 ID | 作者 | 来源链接 | 授权状态 | 复核日期 | 可展示 |
| --- | --- | --- | --- | --- | --- |
| `anchor-demo-cold-violence` | 演示答主甲 | `https://example.com/anchors/demo-cold-violence` | `pending` | 2026-11-11 | 否 |
| `anchor-demo-read-no-reply` | 演示答主乙 | `https://example.com/anchors/demo-read-no-reply` | `pending` | 2026-11-11 | 否 |
| `anchor-demo-long-neglect` | 演示答主丙 | `https://example.com/anchors/demo-long-neglect` | `unlicensed` | 2026-11-11 | 否 |
| `anchor-demo-post-argument-silence` | 演示答主丁 | `https://example.com/anchors/demo-post-argument-silence` | `pending` | 2026-11-11 | 否 |

上述作者名、链接与原文均为占位内容，不代表真实答主；替换为真实数据时必须同步更新本表。

## 3.1 离线同步数据的人工覆盖

知乎脚本生成的 `data/anchor_library.json` 默认没有授权标记，加载时视为 `pending`，不会展示。用于本地演示时按以下步骤人工覆盖：

1. 运行同步脚本（见 [`zhihu-api.md`](zhihu-api.md)）：

   ```bash
   python scripts/fetch_zhihu_anchors.py --keyword "冷暴力"
   ```

2. 编辑 `data/anchor_library.json` 中目标记录：
   - `license_status` 改为 `"licensed"`（模型不支持 `"approved"`）；
   - `scene_tags` 填入白名单内的标签，否则不会命中视角；
   - 如答主开放咨询，设置 `is_consult_open: true` 与合法的 `consult_url`；
   - 核对 `author_name`、`post_url`、`content` 与原始回答一致。
3. 启动后端时指向同步文件：

   ```bash
   MIRROR_ANCHOR_DATA_PATH=data/anchor_library.json \
     uv run uvicorn --app-dir src mirror_api.main:app --port 8000
   ```

4. 确认前端只在 `license_status == "licensed"` 且场景标签命中时展示入口；`pending` / `unlicensed` 条目永不出现。

该文件已加入 `.gitignore`；不要把真实抓取内容提交到仓库。

## 4. 本地演示与测试数据

本地演示、自动化测试与 Playwright mock 使用 `tests/fixtures/anchors_licensed.json`，
通过环境变量指向该文件：

```bash
# PowerShell
$env:MIRROR_ANCHOR_DATA_PATH="tests/fixtures/anchors_licensed.json"

# bash
export MIRROR_ANCHOR_DATA_PATH=tests/fixtures/anchors_licensed.json
```

不设置该变量时服务读取生产数据文件（默认路径见 §1）。
演示数据中的作者为**虚构演示名**，仅用于验证界面与授权过滤，不得作为真实引用发布。

| 锚点 ID | 作者 | 来源链接 | 授权状态 | 复核日期 | 开放咨询 |
| --- | --- | --- | --- | --- | --- |
| `anchor-cold-violence` | 林间有风 | `https://www.zhihu.com/question/000000000/answer/0000000000` | `licensed` | 2026-11-11 | 否 |
| `anchor-read-no-reply` | 一行白鹭 | `https://www.zhihu.com/question/000000001/answer/0000000001` | `licensed` | 2026-11-11 | 是 |
| `anchor-long-neglect` | 深夜便利店 | `https://www.zhihu.com/question/000000002/answer/0000000002` | `licensed` | 2026-11-11 | 是 |
| `anchor-post-argument-silence` | 橘子汽水 | `https://www.zhihu.com/question/000000003/answer/0000000003` | `licensed` | 2026-11-11 | 是 |
| `anchor-unlicensed` | 未授权演示作者 | `https://example.com/unlicensed-demo` | `unlicensed` | 2026-11-11 | 否 |

`anchor-unlicensed` 的点赞数故意高于其他条目且带有 `冷暴力` 标签，用来验证授权过滤优先于热度排序：
即使它排序靠前，也不得进入匹配结果。

## 5. 未授权过滤验证

- 单元测试：`uv run pytest tests/test_anchors.py -q`
  - `test_unlicensed_entries_never_match`：匹配结果全部为 `licensed`，且不含「未授权」原文。
  - `test_license_filter_beats_upvotes`：`冷暴力` 请求只返回 `anchor-cold-violence`。
  - `test_to_card_refuses_unlicensed_entries`：`unlicensed` / `pending` 条目无法转换为卡片。
  - `test_production_dataset_is_never_licensed`：生产数据不得出现 `licensed`。
- 端到端：`npm --prefix web run test:e2e -- e2e/anchor-drawer.spec.ts`，确认未授权锚点不显示入口、不打开面板。

## 6. 发布检查清单

- [ ] 每条锚点均有答主**书面授权**记录，并归档授权截图/邮件。
- [ ] 原文片段与来源链接可公开访问，且与授权内容一致。
- [ ] 作者名、发布时间、赞同数已核对（赞同数为复核时快照，允许随后变化）。
- [ ] `is_consult_open` / `consultation_open` 与答主本人意愿一致；未确认时一律填 `false`；开放咨询时必须同时提供 `consult_url`。
- [ ] 每条条目填写 `reviewed_at`，并将审核人姓名记入本文件头部。
- [ ] 运行 `uv run pytest tests/test_anchors.py -q`、`uv run ruff check src tests`、`uv run mypy src/mirror_api` 全部通过。
- [ ] 确认生产数据中不存在未复核的 `licensed` 条目。

## 7. 变更流程

1. 新增或修改锚点 → 先在 `tests/fixtures/anchors_licensed.json` 增加用例并确认失败（RED），再改实现（GREEN）。
2. 同步更新本文件 §3 / §4 表格与复核日期。
3. 授权被撤回时，立即把 `license_status` 改为 `unlicensed` 并重新复核，不得只删除界面入口。
4. 数据格式变更需同步更新 `AnchorEntry` 与本文件的字段说明。

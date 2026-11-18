# 照见（Mirror）

一个把关系困惑拆成「可观察事实」与「可追溯推演」的关系分析工具。它坚持**事实与解读分离**，不做情感陪伴，也不提供聊天入口。

## 核心功能

- **事实提取（带证据 ID）**：只保留可观察的行为、语言、时间与场景，每条事实分配 `E-###` 证据 ID。
- **解读分离（置信度推演）**：生成 2–3 条替代视角，每条绑定证据、标注置信度；无据与低置信度默认折叠。
- **真实锚点匹配**：从知乎官方 API 离线同步真实经历，按场景标签匹配；只展示已授权内容。
- **行动卡生成**：把分析收束成一个可以在现实中执行的问题或低风险行为，结果页只有三个出口。

## 它做什么

1. **双字段输入**：把「发生了什么」和「我当时怎么想的」分开填写。
2. **提交前校验**：事实字段为空、出现推断语言、或命中危机信号时，在调用任何模型之前拦下。
3. **三次独立串行调用**：事实提取 → 替代视角 → 最小行动。每次调用使用独立 Prompt 与独立请求，不共享对话历史。
4. **事实与推演分层**：每条事实带 `E-###` 证据 ID；每条视角带 `evidence_ids`、置信度、是否有据；无据与低置信度默认折叠。
5. **三个出口**：`再看一遍` / `补充信息` / `回到现实`。结果页没有任何自由文本输入。
6. **真实锚点匹配**：从知乎官方 API 离线同步真实经历；只展示已授权内容，未授权或待审核条目永不出现。点击后只给「去原帖看看」与咨询按钮。
7. **会话止损**：同一会话第三次相似分析时停止，只回显上一轮行动。

## 技术栈

- 后端：Python 3.13、FastAPI、Pydantic v2、pydantic-settings、OpenAI 兼容 SDK
- 前端：Next.js（App Router）、React 19、TypeScript、Playwright
- 无数据库、无账号、无历史持久化

## 环境要求

- [uv](https://docs.astral.sh/uv/)
- Node.js 20+（本项目在 Node 26 上验证）
- 一个 OpenAI 兼容的模型端点与 API Key

## 安装

```bash
uv sync
npm --prefix web install
npm --prefix web exec -- playwright install chromium
```

复制配置样例：

```bash
cp .env.example .env
cp web/.env.local.example web/.env.local
```

在 `.env` 中填写 `MIRROR_OPENAI_API_KEY`，必要时填写 `MIRROR_OPENAI_BASE_URL` 与 `MIRROR_OPENAI_MODEL`。

## 启动

后端：

```bash
uv run uvicorn --app-dir src mirror_api.main:app --port 8000
```

前端：

```bash
npm --prefix web run dev
```

打开 `http://localhost:3000`。前端默认通过 Next.js rewrite 把 `/api/*` 代理到 `http://localhost:8000`；如需直连，设置 `NEXT_PUBLIC_API_BASE`。

## 演示流程

1. **首次打开**：播放约 2 秒 SplashScreen——「照见 MIRROR」先淡入，主理念文案随后出现，2.0 秒后遮罩淡出并露出表单。同一会话刷新不会重复播放。
2. **提交分析**：填写「发生了什么」与「我当时怎么想的」，经过情绪确认过渡后进入结果页。
3. **回到现实**：点击结果页的「回到现实」进入 ExitScreen；系统按本次分析基调从静态池随机抽取一句赠言，页面只有「我已准备好，去面对现实」与底部彩蛋入口。
4. **隐藏彩蛋**：点击底部「如果你觉得现在有些沉重，可以点这里」，赠言下方会淡入一条心理学/沟通贴士，入口文字隐藏，不跳转页面。
5. **关闭**：点击主按钮后白色遮罩淡出，清空本轮结果与开屏标记，回到输入页。Splash 与 ExitScreen 都没有文本输入或聊天入口。

## 测试与校验

```bash
uv run pytest
uv run ruff check src tests scripts
uv run mypy src/mirror_api

npm --prefix web run typecheck
npm --prefix web run build
npm --prefix web run test:e2e
```

OpenSpec 校验：

```bash
openspec validate --all --strict
```

## 演示数据

- **锚点数据不需要知乎 API Key**：未配置外部同步文件时，服务读取内置 `src/mirror_api/data/anchors.json`。该文件当前全部为 `pending`/`unlicensed`，因此默认不展示锚点；本地演示可设置 `MIRROR_ANCHOR_DATA_PATH=tests/fixtures/anchors_licensed.json`。
- **分析本身仍需要模型 Key**：未配置 `MIRROR_OPENAI_API_KEY` 时，分析接口会返回 502 并提示模型服务未配置；这是模型配置问题，与锚点回退无关。
- 知乎同步数据缺失或损坏时，服务会回退到内置锚点文件；两者都不可用时使用空锚点库，保证应用仍可启动。

## 验收证据

五项承诺的命令、期望输出与实际结果记录在 [`docs/verification.md`](docs/verification.md)。

## 锚点数据：上线门槛

`src/mirror_api/data/anchors.json` 是占位数据，所有条目的授权状态均为 `pending` 或 `unlicensed`，因此**默认运行时不会出现任何锚点**。这是有意的：没有真实授权，就不能把虚构内容标成「真实经历」。

上线前必须：

1. 取得答主对原文引用与展示的明确授权；
2. 把对应条目改为 `licensed`，并记录 `reviewed_at`；
3. 按 [`docs/anchors.md`](docs/anchors.md) 的清单逐条复核。

本地演示可临时使用测试夹具（虚构作者、仅用于演示）：

```bash
MIRROR_ANCHOR_DATA_PATH=tests/fixtures/anchors_licensed.json \
  uv run uvicorn --app-dir src mirror_api.main:app --port 8000
```

## 知乎锚点同步

离线脚本从知乎开放平台拉取真实经历，生成 `data/anchor_library.json`。支持两种模式：

```bash
# 关键词搜索：动态发现 Question ID，再聚合回答
python scripts/fetch_zhihu_anchors.py --keyword "冷暴力"

# 指定问题 ID
python scripts/fetch_zhihu_anchors.py --question-id 123456789
```

需要 `.env` 中的 `ZHIHU_ACCESS_SECRET`；搜索失败可用 `ZHIHU_QUESTION_ID` 兜底。完整说明、字段清洗与人工授权步骤见 [`scripts/README.md`](scripts/README.md)。自动抓取不等于授权：条目默认 `pending`，必须人工改为 `licensed` 并补场景标签后才会展示。

## 危机信号

危机检测是确定性的关键词与简单否定处理，不调用模型。命中后不生成任何分析内容，只展示安全提示与热线。词表、复核日期与红队用例见 [`docs/safety.md`](docs/safety.md)。

## 隐私

- 不写数据库，不写用户数据文件。
- 日志只包含分析 ID、阶段、状态与耗时，不记录原始输入或分析正文。
- 会话只存在进程内存，包含文本 3-gram 指纹、上一轮行动与时间戳，不保存原文；进程重启即清空。
- 浏览器侧结果只存在 `sessionStorage`，关闭标签页即清除。

## 目录

```
src/mirror_api/        FastAPI 服务、流水线、校验、锚点、会话
src/hackathon_code/    原始空包，保持不动
scripts/               离线工具（知乎锚点同步、事实纯净性检查）
tests/                 pytest 单元与验收测试
web/                   Next.js 单页前端与 Playwright e2e
docs/                  API、安全、锚点与验收文档
openspec/              变更提案、设计、spec 与任务清单
```

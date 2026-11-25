# 照见（Mirror）

一个把关系困惑拆成「可观察事实」与「可追溯推演」的关系分析工具。它坚持**事实与解读分离**，不做情感陪伴，也不提供聊天入口。

## 核心功能

- **事实提取（带证据 ID）**：只保留可观察的行为、语言、时间与场景，每条事实分配 `E-###` 证据 ID。
- **解读分离（置信度推演）**：生成 2–3 条替代视角，每条绑定证据、标注置信度；无据与低置信度默认折叠。
- **真实经历索引**：分析后通过官方知乎 CLI 检索，只展示答主、问题标题与跳转链接，不展示正文。
- **行动卡生成**：把分析收束成一个可以在现实中执行的问题或低风险行为，结果页只有三个出口。

## 它做什么

1. **双字段输入**：把「发生了什么」和「我当时怎么想的」分开填写。
2. **提交前校验**：事实字段为空、出现推断语言、或命中危机信号时，在调用任何模型之前拦下。
3. **三次独立串行调用**：事实提取 → 替代视角 → 最小行动。每次调用使用独立 Prompt 与独立请求，不共享对话历史。
4. **事实与推演分层**：每条事实带 `E-###` 证据 ID；每条视角带 `evidence_ids`、置信度、是否有据；无据与低置信度默认折叠。
5. **三个出口**：`再看一遍` / `补充信息` / `回到现实`。结果页没有任何自由文本输入。
6. **真实经历索引**：分析前确认关系上下文；分析后通过官方知乎 CLI 检索相似经历。面板只展示 `@答主`、`《问题标题》`与前端生成的场景标签，唯一出口是「去知乎看看完整经历」。关系不确定时先补充关系，补充后只重匹配锚点。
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

- **分析需要模型 Key**：未配置 `MIRROR_OPENAI_API_KEY` 时，分析接口返回 502 并提示模型服务未配置。
- **锚点索引可选**：未安装或未配置知乎 CLI 时，分析仍正常返回，`anchor_indexes` 为空，前端显示知乎直搜兜底。
- **不读取本地锚点文件**：运行时没有静态锚点数据，也没有离线同步文件。

## 验收证据

五项承诺的命令、期望输出与实际结果记录在 [`docs/verification.md`](docs/verification.md)。

## 知乎 CLI 索引

分析完成后，后端从事实中提取具体的主体 + 行为词，再执行官方知乎 CLI：

```text
<可执行文件> search zhihu --query <used_keyword> --count 5
```

示例：`男朋友不回消息` → `男朋友 不回消息`，`同事抢功` → `同事 抢功`，`父母贬低` → `父母 贬低`。

配置 `.env`：

```env
ZHIHU_CLI_COMMAND=            # 留空时回退 PATH 中的 zhihu-cli
ZHIHU_CLI_TIMEOUT_SECONDS=3
ZHIHU_CLI_DAILY_QUOTA=5000
ZHIHU_CLI_LIMIT=5
```

- 分析前先确认关系上下文；只有「他/她」时会先询问关系，避免把「男朋友」搜成泛化的「不回消息」。
- 只保留 `ContentType == "Answer"` 的候选，再做一次关系类型 + 冲突性质的双轴语义重排；只有内核匹配的候选进入 `anchor_indexes`。
- `ContentText` 只在内存中用于重排，不返回前端、不写日志、不持久化；Article 与长正文会被丢弃。
- 关系选择「不确定」时不调用 CLI，也不提供直搜；结果页显示「补充关系后再匹配」。用户补充关系后只重匹配锚点，最多 2 次。
- 关系已匹配或未匹配时，结果页仍保留「关系不对？修改」入口；纠错只重跑锚点，不重跑分析。
- `used_keyword` 是实际传给 `--query` 的词；没有具体词或配额耗尽、未调用 CLI 时为 `null`，前端不伪造搜索入口。重排超时/失败时返回空索引，分析仍为 200。
- 每日调用默认上限 5000，单次超时 3 秒。
- CLI 缺失、非 0 退出、超时、输出不可解析或配额耗尽时，返回空索引，分析仍为 200；`used_keyword` 非空时显示直搜文案，`null` 时只显示主句。
- 鉴权由 CLI 自己管理，应用不读取知乎 Access Secret。详见 [`docs/zhihu-api.md`](docs/zhihu-api.md) 与 [`docs/anchors.md`](docs/anchors.md)。

## 危机信号

危机检测是确定性的关键词与简单否定处理，不调用模型。命中后不生成任何分析内容，只展示安全提示与热线。词表、复核日期与红队用例见 [`docs/safety.md`](docs/safety.md)。

## 隐私

- 不写数据库，不写用户数据文件。
- 日志只包含分析 ID、阶段、状态与耗时，不记录原始输入或分析正文。
- 会话只存在进程内存，包含文本 3-gram 指纹、上一轮行动与时间戳，不保存原文；进程重启即清空。
- 浏览器侧结果只存在 `sessionStorage`，关闭标签页即清除。

## 目录

```
src/mirror_api/        FastAPI 服务、流水线、校验、CLI 索引、会话
src/hackathon_code/    原始空包，保持不动
scripts/               本地检查工具（事实纯净性检查）
tests/                 pytest 单元与验收测试
web/                   Next.js 单页前端与 Playwright e2e
docs/                  API、安全、锚点与验收文档
openspec/              变更提案、设计、spec 与任务清单
```

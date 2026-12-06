# 照见（Mirror）

一个把关系困惑拆成「可观察事实」与「可追溯推演」的关系分析工具。它坚持**事实与解读分离**，不做情感陪伴，也不提供聊天入口。

[![CI](https://github.com/RyanYoung123/relationship-mirror/actions/workflows/ci.yml/badge.svg)](https://github.com/RyanYoung123/relationship-mirror/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

| 开屏 | 输入 |
| --- | --- |
| ![开屏](docs/images/splash.png) | ![输入](docs/images/intake.png) |
| **分析结果** | **真实经历索引** |
| ![结果](docs/images/result.png) | ![锚点](docs/images/anchors.png) |

## 快速开始（Docker）

需要 Docker Desktop（或 Docker Engine + Compose v2）。

```bash
git clone https://github.com/RyanYoung123/relationship-mirror.git
cd relationship-mirror
cp .env.example .env
# 编辑 .env，填入 MIRROR_OPENAI_API_KEY
docker compose up --build
```

打开 `http://localhost:3000`。首次构建需要几分钟；Compose 只发布 3000 端口，后端只在内部网络中访问。未配置 Key 时应用仍可启动与查看界面，提交分析会返回可读的 502 提示。

## 本地开发

环境要求：

- [uv](https://docs.astral.sh/uv/)
- Node.js 20+（本项目在 Node 26 上验证）
- 一个 OpenAI 兼容的模型端点与 API Key

安装依赖：

```bash
uv sync
npm --prefix web install
npm --prefix web exec -- playwright install chromium
```

复制配置样例（已在本地有 `.env` 时不要覆盖）：

```bash
cp .env.example .env
cp web/.env.local.example web/.env.local
```

在 `.env` 中填写 `MIRROR_OPENAI_API_KEY`；默认模型为 `gpt-4o-mini`，如需自定义端点再填写 `MIRROR_OPENAI_BASE_URL`。

启动后端：

```bash
uv run uvicorn --app-dir src mirror_api.main:app --port 8000
```

启动前端：

```bash
npm --prefix web run dev
```

打开 `http://localhost:3000`。前端默认通过 Next.js rewrite 把 `/api/*` 代理到 `http://localhost:8000`；如需直连，设置 `NEXT_PUBLIC_API_BASE`。

## 环境变量

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `MIRROR_OPENAI_API_KEY` | 分析所需的模型 Key；留空时分析接口返回 502 | 空 |
| `MIRROR_OPENAI_MODEL` | 模型名 | `gpt-4o-mini` |
| `MIRROR_OPENAI_BASE_URL` | 可选，OpenAI 兼容端点 | 空 |
| `MIRROR_SESSION_TTL_SECONDS` | 会话内存有效期 | `1800` |
| `MIRROR_SESSION_SIMILARITY_THRESHOLD` | 相似分析判定阈值 | `0.82` |
| `MIRROR_ANCHOR_DATA_PATH` | 本地锚点数据文件 | `src/mirror_api/data/anchors.json` |
| `ZHIHU_CLI_COMMAND` | 知乎 CLI 可执行文件；留空回退 PATH | 空 |
| `ZHIHU_CLI_TIMEOUT_SECONDS` | 单次 CLI 超时（秒） | `3` |
| `ZHIHU_CLI_DAILY_QUOTA` | CLI 每日调用上限 | `5000` |
| `ZHIHU_CLI_LIMIT` | 每次检索结果数 | `5` |
| `MIRROR_ANCHOR_RERANK_ENABLED` | 是否启用锚点语义重排 | `true` |
| `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` | 重排超时（秒） | `5` |
| `API_PROXY_TARGET` | Next.js 构建期 rewrite 目标（Compose 中为 `http://backend:8000`） | `http://localhost:8000` |
| `NEXT_PUBLIC_API_BASE` | 可选，浏览器直连的后端地址 | 空 |
| `ZHIHU_ACCESS_SECRET` | 仅离线同步脚本使用，不进入 FastAPI 运行时 | 空 |

## 架构

```text
Browser (Next.js :3000)
  └─ /api/* rewrite → FastAPI :8000
        ├─ /api/intake/validate   deterministic guards, no LLM
        ├─ /api/analyses          facts → perspectives → action (3 LLM calls)
        └─ /api/anchors/rematch   zhihu-cli → semantic rerank
```

无数据库、无账号、无历史持久化。会话只存在进程内存，浏览器侧结果只存在 `sessionStorage`。

## 排障

- **`docker compose` 提示找不到 `.env`**：先执行 `cp .env.example .env`。Compose 通过 `env_file` 读取它。
- **分析返回 502「模型服务未配置」**：在 `.env` 中填写 `MIRROR_OPENAI_API_KEY`，然后 `docker compose up -d` 重建后端。
- **3000 端口被占用**：先 `docker compose down`，或把 `docker-compose.yml` 中的 `"3000:3000"` 改成其他宿主端口。
- **结果页没有真实经历索引**：知乎 CLI 是可选能力。未安装或未配置 `ZHIHU_CLI_COMMAND` 时分析仍正常返回，锚点区域展示空态与话题推荐。

## 核心功能

- **事实提取（带证据 ID）**：只保留可观察的行为、语言、时间与场景，每条事实分配 `E-###` 证据 ID。
- **解读分离（置信度推演）**：生成 2–3 条替代视角，每条绑定证据、标注置信度；无据与低置信度默认折叠。
- **真实经历索引**：分析后通过官方知乎 CLI 检索，只展示答主、问题标题与跳转链接，不展示正文。
- **行动卡生成**：把分析收束成一个可以在现实中执行的问题或低风险行为，结果页只有三个出口。
- **本地状态可控**：输入页与结果页都可「清空并重新开始」；输入页底部提供数据与隐私说明弹窗。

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

## 演示流程

1. **首次打开**：播放约 2 秒 SplashScreen——「照见 MIRROR」先淡入，主理念文案随后出现，2.0 秒后遮罩淡出并露出表单。同一会话刷新不会重复播放。
2. **提交分析**：填写「发生了什么」与「我当时怎么想的」。提交后按 0–1.5s / 1.5–3.5s / 3.5s–接口返回 展示三句加载文案，第三句带省略号呼吸动画；遮罩总展示时长不少于 4.5 秒。
3. **隐私与重置**：输入页底部可打开「数据与隐私说明」弹窗；输入页或结果页角落可「清空并重新开始」。重置会清空输入、回到输入页并清除本机结果缓存，但保留 Splash 的开屏标记。
4. **回到现实**：点击结果页的「回到现实」进入 ExitScreen；系统按本次分析基调从静态池随机抽取一句赠言，页面只有「我已准备好，去面对现实」与底部彩蛋入口。
5. **隐藏彩蛋**：点击底部「如果你觉得现在有些沉重，可以点这里」，赠言下方会淡入一条心理学/沟通贴士，入口文字隐藏，不跳转页面。
6. **关闭**：点击主按钮后白色遮罩淡出，清空本轮结果与开屏标记，回到输入页。Splash 与 ExitScreen 都没有文本输入或聊天入口。

## 视觉与交互

- 标题沿用思源宋体，正文沿用思源黑体/苹方；证据 ID 与字数使用 JetBrains Mono 等宽回退栈，未安装时回退到系统字体，不要求远程下载。
- 事实与想法输入框使用不同的边框/背景区分，右下显示字数（`/2000`），达到 1500 字时轻提示「请尽量简短」。
- 锚点面板以右侧档案抽屉滑入，背景模糊 10px、轻微阴影，出口按钮带外链箭头；空态仅展示望远镜线稿，不使用人物或 AI 人格。
- 弹窗与抽屉动效使用 350ms 的 ease-out/ease-in-out，页面底部保留不少于 40px 的留白，避免操作区贴边。

## 测试与校验

```bash
uv run pytest
uv run ruff check src tests scripts
uv run mypy src/mirror_api

npm --prefix web run typecheck
npm --prefix web run build
npm --prefix web run test:e2e
npm --prefix web run screenshots
```

`npm --prefix web run screenshots` 会用 Playwright 与 mock API 重新生成 `docs/images/` 下的四张 README 截图。

OpenSpec 校验：

```bash
openspec validate --all --strict
```

## 演示数据

- **分析需要模型 Key**：未配置 `MIRROR_OPENAI_API_KEY` 时，分析接口返回 502 并提示模型服务未配置。
- **锚点索引可选**：未安装或未配置知乎 CLI 时，分析仍正常返回，`anchor_indexes` 为空并提供「亲密关系与沟通」话题推荐；有 `used_keyword` 时再显示次级直搜。
- **不读取本地锚点文件**：运行时没有静态锚点数据，也没有离线同步文件。

## 验收证据

五项承诺的命令、期望输出与实际结果记录在 [`docs/verification.md`](docs/verification.md)。

## 知乎 CLI 索引

分析完成后，后端从事实中提取具体的主体 + 行为词，再执行官方知乎 CLI：

```text
<可执行文件> search zhihu --query <used_keyword> --count 5
```

示例：`男朋友不回消息` → `男朋友 不回消息`，`同事抢功` → `同事 抢功`，`父母贬低` → `父母 贬低`，`借给好朋友 5000 块且对方不还` → `朋友 借钱不还`，`同组老员工冒领方案功劳` → `同事 抢功`。查询主体会把 `好朋友` 归一为 `朋友`、`老员工` 归一为 `同事`。

配置 `.env`：

```env
ZHIHU_CLI_COMMAND=            # 留空时回退 PATH 中的 zhihu-cli
ZHIHU_CLI_TIMEOUT_SECONDS=3
ZHIHU_CLI_DAILY_QUOTA=5000
ZHIHU_CLI_LIMIT=5
```

- 分析前先确认关系上下文；关系词表覆盖同义词（如「好朋友」「好友」「老员工」），并优先识别「我借给好朋友」「同组的老员工」这类目标模式，避免把后文旁观的「领导」或第三方关系误当成冲突对象。只有「他/她」或目标不明确时才询问关系。
- 低置信度关系输入可调用一次结构化 LLM 解析器；高置信度输入不调用。解析结果必须带可验证的原文证据与置信度，失败或低于阈值时回退到关系选择器，不阻塞分析。
- 只保留 `ContentType == "Answer"` 的候选，再做一次关系类型 + 冲突性质的双轴语义重排；只有内核匹配的候选进入 `anchor_indexes`。
- `ContentText` 只在内存中用于重排，不返回前端、不写日志、不持久化；Article 与长正文会被丢弃。
- 关系选择「不确定」时不调用 CLI，也不提供直搜；结果页显示「补充关系后再匹配」。用户补充关系后只重匹配锚点，最多 2 次。
- 关系已匹配或未匹配时，结果页仍保留「关系不对？修改」入口；纠错只重跑锚点，不重跑分析。
- `used_keyword` 是实际传给 `--query` 的词；没有具体词或配额耗尽、未调用 CLI 时为 `null`，前端不伪造搜索入口。重排超时/失败时返回空索引，分析仍为 200。
- 每日调用默认上限 5000，单次超时 3 秒。
- CLI 缺失、非 0 退出、超时、输出不可解析或重排异常时，返回 `anchor_status=error` 与空索引，分析仍为 200；前端显示固定的加粗善意降级文案，不展示错误码、红色警告或直搜。
- 成功但无匹配返回 `anchor_status=no_match`：显示「暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。」，并按 `anchor_topic` 展示话题推荐：伴侣→亲密关系、家庭→家庭关系、职场→职场沟通与边界、朋友→朋友关系、陌生人→人际边界、未知→人际关系。`used_keyword` 非空时才弱化展示直搜。
- 配额耗尽属于正常降级，返回 `anchor_status=no_match`，不视为技术异常。
- 鉴权由 CLI 自己管理，应用不读取知乎 Access Secret。详见 [`docs/zhihu-api.md`](docs/zhihu-api.md) 与 [`docs/anchors.md`](docs/anchors.md)。

## 危机信号

危机检测是确定性的关键词与简单否定处理，不调用模型。命中后不生成任何分析内容，只展示安全提示与热线。词表、复核日期与红队用例见 [`docs/safety.md`](docs/safety.md)。

## 隐私

- 不写数据库，不写用户数据文件。
- 日志只包含分析 ID、阶段、状态与耗时，不记录原始输入、分析正文、关键词、stdout 或 stderr。
- 会话只存在进程内存，包含文本 3-gram 指纹、上一轮行动与时间戳，不保存原文；进程重启即清空。
- 浏览器侧结果只存在 `sessionStorage`，作为当前页面会话缓存；刷新不会恢复旧结果，并会清除 `mirror:last-result`，关闭标签页即销毁。
- 输入页底部「数据与隐私说明」弹窗固定声明：不保存输入、刷新即焚、索引与跳转。
- 「清空并重新开始」只清除输入与 `mirror:last-result`，必须保留 `mirror:splash-seen`，不会再次播放开屏。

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

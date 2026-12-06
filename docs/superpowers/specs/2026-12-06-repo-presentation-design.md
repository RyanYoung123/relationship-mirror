# 仓库展示与交付完善设计（2026-12-06）

## 目标

让评委在 5 分钟内看懂项目价值，并能用一条命令跑起来；同时让仓库首页看起来完整、可信。

## 范围

- CI：GitHub Actions 覆盖后端质量、前端类型/构建、e2e、Docker 镜像构建
- 本地交付：Docker Compose 一键启动，保留原有 uv + npm 本地流程
- 展示：真实 UI 截图 + README 重构 + GitHub 仓库描述/topics
- 安全：开启 secret scanning 与 push protection

## 非目标

- 不做在线 Demo 部署（Vercel/Render）
- 不新增账号、数据库、持久化
- 不重做 UI 或交互
- 不把真实 API Key 写入任何被跟踪文件

## 约束

- 默认 CI MUST NOT 调用真实知乎 CLI（沿用 `ZHIHU_CLI_LIVE` 开关）
- 前端通过 Next rewrite 代理 `/api/*`，线上目标由 `API_PROXY_TARGET` 决定
- Next.js 版本有 breaking changes，改 `next.config.ts` 前必须阅读 `web/node_modules/next/dist/docs/`
- 仓库已公开，提交前扫描真实密钥
- 所有改动直接提交到 `main` 并推送

## 方案（已选 A）

### 1. Docker Compose

- `Dockerfile`（后端）：`python:3.13-slim` + `uv`，多阶段，非 root，暴露 8000
- `web/Dockerfile`（前端）：`node:22-alpine` 多阶段，Next `standalone` 输出，构建参数 `API_PROXY_TARGET=http://backend:8000`
- `docker-compose.yml`：`backend` + `web`，后端 `/healthz` healthcheck，前端 `depends_on: service_healthy`，仅暴露 3000
- `.dockerignore`：排除 `.git`、`.venv`、`node_modules`、缓存、测试产物
- README 增加「Docker 一键启动」章节，要求只填 `.env` 中的模型 Key

### 2. CI（`.github/workflows/ci.yml`）

四个并行 job：

| job | 内容 |
| --- | --- |
| `backend` | `uv sync --frozen`、ruff、mypy、pytest |
| `web` | `npm ci`、typecheck、build |
| `e2e` | Playwright chromium，上传失败 trace（可选） |
| `docker` | `docker build` 前后端镜像，不推送 |

- 触发：`push` 到 `main`、所有 `pull_request`
- 使用 `concurrency` 取消同分支旧运行
- 缓存 uv、npm、Playwright 浏览器
- 不设置 `ZHIHU_CLI_LIVE`

### 3. 截图

- 新增 Playwright 用例（复用 `web/e2e/fixtures.ts` 的 `mockApi`），输出到 `docs/images/`
- 固定视口 1280×900，截图：
  1. 开屏 `splash.png`
  2. 输入页 `intake.png`
  3. 结果页（事实/视角/行动）`result.png`
  4. 锚点抽屉或空态 `anchors.png`
- 截图脚本默认不进入常规 e2e 断言，只生成文件；README 引用相对路径

### 4. README 与仓库首页

- 顶部：一句话定位、CI 徽章、四张截图（2×2）
- 快速开始：Docker Compose（首选）→ 本地 uv + npm
- 环境变量表：模型、知乎 CLI、对话/锚点配置
- 架构：请求流（Next → FastAPI → 三次 LLM → 知乎 CLI）
- 部署与排障：常见错误（无 Key、端口占用、CLI 缺失）
- 保留现有功能、隐私、验收证据章节并调整顺序
- GitHub About：描述 + topics（`fastapi`、`nextjs`、`relationship-analysis`、`openai`、`playwright`）
- 开启 secret scanning + push protection（通过 `gh api`，需用户先 `gh auth login`）

## 关键取舍

- 选多阶段镜像而非单容器：评委体验更接近真实部署，问题可定位
- e2e 进 CI：慢 5 分钟，但这是项目最有价值的验收
- 截图用真实渲染而非生成图：避免展示与产品不一致

## 留给实现阶段

- 截图的具体文案与构图（以现有 UI 为准）
- CI 是否上传 Playwright trace（默认仅失败时上传）
- Docker 构建缓存与镜像体积优化细节

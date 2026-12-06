# Repository Presentation & Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a judge-ready repository: one-command Docker startup, four-job CI, real UI screenshots, a restructured README, and GitHub security/repo settings.

**Architecture:** The backend runs in a non-root `python:3.13-slim` image built with uv. The Next.js app is built as a `node:22-alpine` standalone image whose `/api/*` rewrite targets `http://backend:8000` at build time. Compose wires the two services with a `/healthz` healthcheck and exposes only port 3000. GitHub Actions runs backend, web, e2e, and Docker jobs in parallel. Playwright with the existing mock API captures four screenshots used by the README.

**Tech Stack:** Python 3.13, uv 0.13.7, FastAPI, Next.js 16 standalone, Node 22, Docker Compose, GitHub Actions, Playwright 1.65, `gh` CLI.

**Spec:** `docs/superpowers/specs/2026-12-06-repo-presentation-design.md`

## Global Constraints

- Default CI MUST NOT set `ZHIHU_CLI_LIVE`; `tests/test_zhihu_cli_live.py` stays skipped.
- `API_PROXY_TARGET` is a **build-time** input for the Next standalone image; it must be `http://backend:8000` in the web image.
- Compose exposes only `3000`; the backend is reachable only on the Compose network.
- Do not modify UI components, page copy, or behavior. Screenshots use the existing UI.
- Never write a real API key or secret into a tracked file; `.env` stays ignored.
- All changes go directly to `main` and are pushed to `origin` over SSH.
- Commit author and committer: `RyanYoung123 <2396992606@qq.com>`.
- README keeps the existing Chinese voice and all current functional/privacy claims.
- This machine has **no Docker CLI** and **no `gh` CLI**. Docker build/run verification happens in the CI `docker` job; `gh` is installed and authenticated by the user in Task 7.
- Next.js has breaking changes: read `web/node_modules/next/dist/docs/` before editing `web/next.config.ts`.

## Review Focus

- `docker compose up` without `.env` → Compose fails with a clear "env file not found" message; README makes the copy step unmissable.
- `MIRROR_OPENAI_API_KEY` empty → backend still starts and `/healthz` returns 200; `/api/analyses` returns 502 with a readable message, not a crashed container.
- Standalone image missing `.next/static` or `public` → `/` renders styled and references `/_next/static/...`; the image must copy both.
- Proxy target compiled into the wrong host → `http://localhost:3000/api/intake/validate` reaches the backend inside Compose, not `localhost:8000` from inside the web container.
- CI e2e on a clean Ubuntu runner → Playwright starts its own dev server, installs chromium deps, and passes all 82 tests without a pre-running server.

---

## File Structure

- Create `Dockerfile` — backend multi-stage image, non-root, port 8000.
- Create `.dockerignore` — backend build context.
- Create `web/Dockerfile` — Next standalone multi-stage image, port 3000.
- Create `web/.dockerignore` — frontend build context.
- Modify `web/next.config.ts` — add `output: "standalone"`.
- Create `docker-compose.yml` — backend + web, `/healthz` healthcheck, only 3000 published.
- Create `.github/workflows/ci.yml` — `backend`, `web`, `e2e`, `docker` jobs.
- Create `web/playwright.screenshots.config.ts` — screenshot-only Playwright config.
- Create `web/screenshots/capture.spec.ts` — four screenshots.
- Modify `web/package.json` — add `screenshots` script.
- Create `docs/images/{splash,intake,result,anchors}.png` — README images.
- Modify `.env.example` — make the default model usable after copying.
- Modify `README.md` — badges, screenshots, Docker-first quick start, env table, architecture, troubleshooting.

---

### Task 1: Backend container image

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`
- Test: `docker build` + `docker run` (CI when Docker is unavailable locally)

**Interfaces:**
- Produces: image `relationship-mirror-backend:local`; listens on `0.0.0.0:8000`; `GET /healthz` returns `{"status":"ok"}`; runs as user `app`, not root.

- [ ] **Step 1: Verify the build target is missing**

Run: `docker build -t relationship-mirror-backend:local .`
Expected: FAIL with "Cannot locate Dockerfile" (or "docker: command not found" on this machine). Record which failure occurred; if Docker is unavailable, proceed and let the Task 8 CI `docker` job perform the real build.

- [ ] **Step 2: Write `.dockerignore`**

```dockerignore
.git
.gitignore
.venv
__pycache__
.pytest_cache
.mypy_cache
.ruff_cache
*.pyc
.env
web
tests
docs
openspec
```

- [ ] **Step 3: Write `Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

FROM python:3.13-slim AS runtime

RUN useradd --create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY --from=builder --chown=app:app /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

CMD ["uvicorn", "--app-dir", "src", "mirror_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 4: Re-run the build**

Run: `docker build -t relationship-mirror-backend:local .`
Expected: PASS, final image created. If Docker is unavailable, mark this step pending and rely on Task 8's CI `docker` job.

- [ ] **Step 5: Run the container and check health**

Run:
```bash
docker run --rm -d --name mirror-backend-test -p 8000:8000 relationship-mirror-backend:local
curl -fsS http://localhost:8000/healthz
docker stop mirror-backend-test
```
Expected: `{"status":"ok"}`. Also confirm the process is not root with `docker exec mirror-backend-test id -u` before stopping; expected a non-zero uid.

- [ ] **Step 6: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "build: add backend docker image"
```

---

### Task 2: Frontend standalone image

**Files:**
- Modify: `web/next.config.ts`
- Create: `web/Dockerfile`
- Create: `web/.dockerignore`
- Test: `npm --prefix web run build`, then `docker build ./web`

**Interfaces:**
- Consumes: nothing from Task 1 at build time.
- Produces: image `relationship-mirror-web:local`; listens on `0.0.0.0:3000`; proxies `/api/*` to the `API_PROXY_TARGET` build arg (`http://backend:8000` in Compose); serves `public/` and `.next/static` from the standalone output.

- [ ] **Step 1: Read the Next.js standalone guide**

Read: `web/node_modules/next/dist/docs/01-app/03-api-reference/05-config/01-next-config-js/output.md`
Confirm: `output: "standalone"` creates `.next/standalone`, a minimal `server.js`, and that `public` and `.next/static` must be copied into the standalone folder manually.

- [ ] **Step 2: Verify the current build does not produce a standalone server**

Run:
```bash
npm --prefix web run build
Test-Path web/.next/standalone/server.js
```
Expected: build succeeds, `Test-Path` prints `False`.

- [ ] **Step 3: Add standalone output to `web/next.config.ts`**

Keep the existing `rewrites()` function unchanged and add one property:

```ts
const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    const target = process.env.API_PROXY_TARGET ?? "http://localhost:8000";
    return [
      {
        source: "/api/:path*",
        destination: `${target}/api/:path*`,
      },
    ];
  },
};
```

- [ ] **Step 4: Re-run the build and confirm the standalone output**

Run:
```bash
npm --prefix web run build
Test-Path web/.next/standalone/server.js
Test-Path web/.next/static
Test-Path web/public
```
Expected: all three print `True`.

- [ ] **Step 5: Write `web/.dockerignore`**

```dockerignore
node_modules
.next
playwright-report
test-results
.env.local
*.log
```

- [ ] **Step 6: Write `web/Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS builder

WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

ARG API_PROXY_TARGET=http://backend:8000
ENV API_PROXY_TARGET=$API_PROXY_TARGET \
    NEXT_TELEMETRY_DISABLED=1

RUN npm run build

FROM node:22-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 --ingroup nodejs nextjs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3000

CMD ["node", "server.js"]
```

- [ ] **Step 7: Build the web image**

Run:
```bash
docker build -t relationship-mirror-web:local --build-arg API_PROXY_TARGET=http://backend:8000 ./web
```
Expected: PASS. If Docker is unavailable, mark this step pending and rely on Task 8's CI `docker` job.

- [ ] **Step 8: Commit**

```bash
git add web/next.config.ts web/Dockerfile web/.dockerignore
git commit -m "build: add standalone web docker image"
```

---

### Task 3: Compose stack

**Files:**
- Create: `docker-compose.yml`
- Test: `docker compose config`, `docker compose up -d`, HTTP smoke checks

**Interfaces:**
- Consumes: `Dockerfile` (Task 1) and `web/Dockerfile` (Task 2).
- Produces: `docker compose up --build` publishes `http://localhost:3000`; `backend` is healthy on `/healthz`; `web` starts only after the backend is healthy.

- [ ] **Step 1: Write `docker-compose.yml`**

```yaml
name: relationship-mirror

services:
  backend:
    build:
      context: .
      dockerfile: Dockerfile
    env_file:
      - .env
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status == 200 else 1)"
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 5s
    restart: unless-stopped

  web:
    build:
      context: ./web
      dockerfile: Dockerfile
      args:
        API_PROXY_TARGET: http://backend:8000
    depends_on:
      backend:
        condition: service_healthy
    ports:
      - "3000:3000"
    restart: unless-stopped
```

- [ ] **Step 2: Validate the Compose file**

Run: `docker compose config --quiet`
Expected: no output, exit code 0. If Docker is unavailable, defer to Task 8's CI `docker` job.

- [ ] **Step 3: Start the stack**

Run:
```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
```
Expected: `backend` is `healthy`, `web` is `running`, and only `3000` is published.

- [ ] **Step 4: Smoke-test the standalone web and proxy**

Run:
```bash
curl -fsS http://localhost:3000/ | grep -q '/_next/static/'
curl -fsS -X POST http://localhost:3000/api/intake/validate \
  -H 'Content-Type: application/json' \
  -d '{"facts":"男朋友 6 小时没有回复我发的三条消息","thoughts":"我觉得他不在乎我"}' \
  | grep -q '"status"'
```
Expected: both commands exit 0. The second request reaches the backend through the Compose network.

- [ ] **Step 5: Confirm the empty-key failure is graceful**

Run:
```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://localhost:3000/api/analyses \
  -H 'Content-Type: application/json' \
  -d '{"facts":"男朋友 6 小时没有回复我发的三条消息","thoughts":"我觉得他不在乎我"}'
```
Expected: `502` (the `.env` copied from `.env.example` has an empty key). The backend container must still be running.

- [ ] **Step 6: Confirm missing `.env` fails clearly**

Run:
```bash
mv .env .env.bak
docker compose up -d
mv .env.bak .env
```
Expected: Compose exits non-zero with a message naming the missing `.env` file. Restore `.env` before continuing.

- [ ] **Step 7: Stop the stack**

Run: `docker compose down`

- [ ] **Step 8: Commit**

```bash
git add docker-compose.yml
git commit -m "build: add docker compose stack"
```

---

### Task 4: CI workflow

**Files:**
- Create: `.github/workflows/ci.yml`
- Test: YAML parse, then the first pushed run

**Interfaces:**
- Consumes: `pyproject.toml`, `uv.lock`, `web/package.json`, `web/package-lock.json`, `Dockerfile`, `web/Dockerfile`, `docker-compose.yml`.
- Produces: four parallel checks named `backend`, `web`, `e2e`, `docker`; triggered on pushes to `main` and all pull requests.

- [ ] **Step 1: Write `.github/workflows/ci.yml`**

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

permissions:
  contents: read

jobs:
  backend:
    name: backend
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - uses: astral-sh/setup-uv@v6
        with:
          enable-cache: true
      - run: uv sync --frozen
      - run: uv run ruff check src tests scripts
      - run: uv run mypy src/mirror_api
      - run: uv run pytest

  web:
    name: web
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: web
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
          cache-dependency-path: web/package-lock.json
      - run: npm ci
      - run: npm run typecheck
      - run: npm run build

  e2e:
    name: e2e
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: web
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
          cache-dependency-path: web/package-lock.json
      - run: npm ci
      - run: npx playwright install --with-deps chromium
      - run: npm run test:e2e

  docker:
    name: docker
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build images
        run: |
          cp .env.example .env
          docker compose build
      - name: Start stack and smoke-test
        run: |
          docker compose up -d
          for i in $(seq 1 45); do
            if curl -fsS http://localhost:3000 >/dev/null; then break; fi
            sleep 2
          done
          curl -fsS http://localhost:3000 | grep -q '/_next/static/'
          curl -fsS -X POST http://localhost:3000/api/intake/validate \
            -H 'Content-Type: application/json' \
            -d '{"facts":"男朋友 6 小时没有回复我发的三条消息","thoughts":"我觉得他不在乎我"}' \
            | grep -q '"status"'
          code=$(curl -s -o /dev/null -w '%{http_code}' -X POST http://localhost:3000/api/analyses \
            -H 'Content-Type: application/json' \
            -d '{"facts":"男朋友 6 小时没有回复我发的三条消息","thoughts":"我觉得他不在乎我"}')
          test "$code" = "502"
      - name: Stop stack
        if: always()
        run: docker compose down -v
```

- [ ] **Step 2: Parse-check the workflow YAML**

Run:
```bash
uv run --with pyyaml python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml', encoding='utf-8'))"
```
Expected: no output, exit code 0.

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: add backend, web, e2e, and docker jobs"
```

---

### Task 5: UI screenshots

**Files:**
- Create: `web/playwright.screenshots.config.ts`
- Create: `web/screenshots/capture.spec.ts`
- Modify: `web/package.json`
- Create: `docs/images/splash.png`, `docs/images/intake.png`, `docs/images/result.png`, `docs/images/anchors.png`
- Test: `npm --prefix web run screenshots`

**Interfaces:**
- Consumes: `mockApi`, `okResponse` from `web/e2e/fixtures.ts`; existing test ids `splash-screen`, `intake-form`, `facts-field`, `thoughts-field`, `submit-button`, `result-view`, `anchor-index-trigger`, `anchor-index-panel`.
- Produces: four 1280×900 PNGs at `docs/images/`; the regular e2e suite does not pick up `web/screenshots/`.

- [ ] **Step 1: Write `web/playwright.screenshots.config.ts`**

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./screenshots",
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3000",
    viewport: { width: 1280, height: 900 },
  },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:3000",
    reuseExistingServer: true,
    timeout: 120_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } },
    },
  ],
});
```

- [ ] **Step 2: Write `web/screenshots/capture.spec.ts`**

```ts
import fs from "node:fs";
import path from "node:path";
import { test } from "@playwright/test";

import {
  fillAndSubmit,
  mockApi,
  okResponse,
} from "../e2e/fixtures";

const OUT = path.resolve(__dirname, "../../docs/images");
fs.mkdirSync(OUT, { recursive: true });

test("capture ui screenshots", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("splash-screen").waitFor();
  await page.waitForTimeout(1800);
  await page.screenshot({ path: path.join(OUT, "splash.png") });

  await page.evaluate(() => {
    sessionStorage.setItem("mirror:splash-seen", "1");
  });
  await page.reload();
  await page.getByTestId("intake-form").waitFor();
  await page.getByTestId("facts-field").fill("我发了三条消息，对方 6 小时没有回复");
  await page.getByTestId("thoughts-field").fill("我觉得他不在乎我");
  await page.screenshot({ path: path.join(OUT, "intake.png") });

  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await fillAndSubmit(page);
  await page.getByTestId("result-view").waitFor({ timeout: 15_000 });
  await page.screenshot({ path: path.join(OUT, "result.png"), fullPage: true });

  await page.getByTestId("anchor-index-trigger").click();
  await page.getByTestId("anchor-index-panel").waitFor();
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, "anchors.png") });
});
```

- [ ] **Step 3: Add the `screenshots` script to `web/package.json`**

Add next to the existing scripts:

```json
"screenshots": "playwright test --config playwright.screenshots.config.ts"
```

- [ ] **Step 4: Generate the screenshots**

Run: `npm --prefix web run screenshots`
Expected: `1 passed`; four PNG files appear under `docs/images/`.

- [ ] **Step 5: Verify the files and that the regular suite is unaffected**

Run:
```bash
Get-ChildItem docs/images/*.png | Select-Object Name, Length
npm --prefix web run test:e2e
```
Expected: each PNG is larger than 10 KB; the e2e suite still reports `82 passed` and does not run the screenshot spec.

- [ ] **Step 6: Commit**

```bash
git add web/playwright.screenshots.config.ts web/screenshots/capture.spec.ts web/package.json docs/images
git commit -m "docs: capture real ui screenshots"
```

---

### Task 6: README and env example

**Files:**
- Modify: `README.md`
- Modify: `.env.example`
- Test: link/path checks and a rendered read-through

**Interfaces:**
- Consumes: `docs/images/*.png` (Task 5), `docker-compose.yml` (Task 3), CI workflow filename `ci.yml` (Task 4), `.env.example` values.
- Produces: README whose first screen explains the product, shows four screenshots, and gets a judge from clone to `http://localhost:3000` with one command.

- [ ] **Step 1: Fix the copied `.env` defaults**

In `.env.example`, set the model to the runtime default and make the base URL optional:

```env
MIRROR_OPENAI_API_KEY=
MIRROR_OPENAI_MODEL=gpt-4o-mini
# 可选：自定义 OpenAI 兼容端点
# MIRROR_OPENAI_BASE_URL=
```

Reason: an empty `MIRROR_OPENAI_MODEL=` overrides the `gpt-4o-mini` default in `src/mirror_api/config.py`. After this change, filling only the API key is enough.

- [ ] **Step 2: Rewrite the top of `README.md`**

Keep the title `# 照见（Mirror）` and the existing one-sentence positioning. Insert, in this order:

1. Badges:
   ```markdown
   [![CI](https://github.com/RyanYoung123/relationship-mirror/actions/workflows/ci.yml/badge.svg)](https://github.com/RyanYoung123/relationship-mirror/actions/workflows/ci.yml)
   [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
   ```
2. A two-by-two screenshot table using exactly:
   ```markdown
   | 开屏 | 输入 |
   | --- | --- |
   | ![开屏](docs/images/splash.png) | ![输入](docs/images/intake.png) |
   | **分析结果** | **真实经历索引** |
   | ![结果](docs/images/result.png) | ![锚点](docs/images/anchors.png) |
   ```
3. A `## 快速开始（Docker）` section:
   ```bash
   git clone https://github.com/RyanYoung123/relationship-mirror.git
   cd relationship-mirror
   cp .env.example .env
   # 编辑 .env，填入 MIRROR_OPENAI_API_KEY
   docker compose up --build
   ```
   State that the app is at `http://localhost:3000`, the first build takes a few minutes, and only port 3000 is published.
4. A `## 本地开发` section with the existing `uv sync` / `npm --prefix web install` / Playwright install commands and the two start commands.
5. A `## 环境变量` table with these rows: `MIRROR_OPENAI_API_KEY` (required for analysis), `MIRROR_OPENAI_MODEL` (default `gpt-4o-mini`), `MIRROR_OPENAI_BASE_URL` (optional), `MIRROR_SESSION_TTL_SECONDS` (`1800`), `MIRROR_SESSION_SIMILARITY_THRESHOLD` (`0.82`), `MIRROR_ANCHOR_DATA_PATH`, `ZHIHU_CLI_COMMAND`, `ZHIHU_CLI_TIMEOUT_SECONDS` (`3`), `ZHIHU_CLI_DAILY_QUOTA` (`5000`), `ZHIHU_CLI_LIMIT` (`5`), `MIRROR_ANCHOR_RERANK_ENABLED` (`true`), `MIRROR_ANCHOR_RERANK_TIMEOUT_SECONDS` (`5`), `API_PROXY_TARGET` (Compose build arg, `http://backend:8000`), `NEXT_PUBLIC_API_BASE` (optional direct API base), `ZHIHU_ACCESS_SECRET` (offline sync script only).
6. A `## 架构` section with this request flow:
   ```text
   Browser (Next.js :3000)
     └─ /api/* rewrite → FastAPI :8000
           ├─ /api/intake/validate   deterministic guards, no LLM
           ├─ /api/analyses          facts → perspectives → action (3 LLM calls)
           └─ /api/anchors/rematch   zhihu-cli → semantic rerank
   ```
   Note: no database, no account, no persisted history.
7. A `## 排障` section covering: missing `.env` (`cp .env.example .env`), 502 with "模型服务未配置" (fill `MIRROR_OPENAI_API_KEY`), port 3000 already in use (`docker compose down` or change the host port), and empty anchors (the Zhihu CLI is optional; analysis still works).

- [ ] **Step 3: Keep the existing detailed sections**

Preserve the current `核心功能`, `它做什么`, `技术栈`, `演示流程`, `视觉与交互`, `测试与校验`, `演示数据`, `验收证据`, `知乎 CLI 索引`, `危机信号`, `隐私`, and `目录` sections. Update the `测试与校验` section to add the screenshot command:

```bash
npm --prefix web run screenshots
```

- [ ] **Step 4: Check every introduced path and URL**

Run:
```bash
Test-Path docs/images/splash.png
Test-Path docs/images/intake.png
Test-Path docs/images/result.png
Test-Path docs/images/anchors.png
Test-Path LICENSE
```
Expected: all `True`. Confirm the badge URL contains `RyanYoung123/relationship-mirror/actions/workflows/ci.yml`.

- [ ] **Step 5: Commit**

```bash
git add README.md .env.example
git commit -m "docs: restructure readme for judges"
```

---

### Task 7: GitHub repository settings

**Files:**
- None (remote settings only).

**Interfaces:**
- Consumes: public repository `RyanYoung123/relationship-mirror`.
- Produces: About description, five topics, secret scanning enabled, push protection enabled.

- [ ] **Step 1: Install the GitHub CLI**

Run:
```powershell
winget install --id GitHub.cli -e --accept-source-agreements --accept-package-agreements
```
Expected: `gh --version` works in a new shell. If `gh` is not on `PATH`, use `C:\Program Files\GitHub CLI\gh.exe`.

- [ ] **Step 2: Authenticate (user action)**

Ask the user to run:
```bash
gh auth login --hostname github.com --web --git-protocol ssh
```
They complete the browser flow. Verify with:
```bash
gh auth status
```
Expected: "Logged in to github.com account RyanYoung123".

- [ ] **Step 3: Set the description and topics**

Run:
```bash
gh repo edit RyanYoung123/relationship-mirror \
  --description "把关系困惑拆成可观察事实与可追溯推演的关系分析工具（FastAPI + Next.js）" \
  --add-topic fastapi \
  --add-topic nextjs \
  --add-topic relationship-analysis \
  --add-topic openai \
  --add-topic playwright
```
Expected: command exits 0.

- [ ] **Step 4: Enable secret scanning and push protection**

Run:
```powershell
$body = '{"security_and_analysis":{"secret_scanning":{"status":"enabled"},"secret_scanning_push_protection":{"status":"enabled"}}}'
$body | gh api -X PATCH repos/RyanYoung123/relationship-mirror --input -
```
Expected: JSON response with both statuses set to `enabled`.

- [ ] **Step 5: Verify the settings**

Run:
```bash
gh api repos/RyanYoung123/relationship-mirror --jq '.description, .topics, .security_and_analysis'
```
Expected: the description, the five topics, and both security features enabled.

---

### Task 8: Final verification and push

**Files:**
- None new; fixes only if a check fails.

**Interfaces:**
- Consumes: all tasks.
- Produces: clean `main` equal to `origin/main`; four green CI checks.

- [ ] **Step 1: Run the backend suite**

Run:
```bash
uv run pytest
```
Expected: `447 passed, 1 skipped`.

- [ ] **Step 2: Run backend lint and types**

Run:
```bash
uv run ruff check src tests scripts
uv run mypy src/mirror_api
```
Expected: `All checks passed!` and `Success: no issues found`.

- [ ] **Step 3: Run frontend checks**

Run:
```bash
npm --prefix web run typecheck
npm --prefix web run build
npm --prefix web run test:e2e
npm --prefix web run screenshots
```
Expected: typecheck no output; build succeeds; e2e `82 passed`; screenshots `1 passed`.

- [ ] **Step 4: Verify Docker when available**

Run:
```bash
docker compose build
```
Expected: both images build. If Docker is unavailable on this machine, skip locally; the CI `docker` job is the authoritative check.

- [ ] **Step 5: Scan tracked files for real secrets**

Run:
```powershell
$files = git ls-files
$hits = Select-String -Path $files -Pattern 'sk-[A-Za-z0-9_-]{20,}|MIRROR_OPENAI_API_KEY\s*=\s*[^\s`]+' -ErrorAction SilentlyContinue
if ($hits) { $hits | ForEach-Object { "$($_.Path):$($_.LineNumber)" } } else { "no real key in tracked files" }
```
Expected: only known false positives (`Task.Run`, `disk-`, `mask-`) or `no real key in tracked files`.

- [ ] **Step 6: Commit the design, plan, and any refreshed screenshots, then push**

Run:
```bash
git add docs/superpowers/specs docs/superpowers/plans docs/images
git commit -m "docs: add presentation design, plan, and screenshots"
git status
git push origin main
```
Expected: working tree clean; push succeeds over SSH. If the documents and images were already committed earlier, `git commit` reports nothing to commit; continue.

- [ ] **Step 7: Watch CI until all four jobs finish**

Run:
```bash
gh run list --workflow ci.yml --limit 1
gh run watch --exit-status
```
Expected: `backend`, `web`, `e2e`, `docker` all succeed. If any job fails, read the failing log with `gh run view --log-failed`, fix, commit, push, and repeat.

- [ ] **Step 8: Confirm remote state**

Run:
```bash
git rev-parse HEAD
git ls-remote origin refs/heads/main
git status -sb
```
Expected: both hashes match; status is `## main...origin/main` with no changes.

---

## Self-Review

**Spec coverage:**
- Docker Compose one-command startup → Tasks 1–3.
- Four parallel CI jobs → Task 4.
- Real Playwright screenshots → Task 5.
- README badges/screenshots/quick start/env/architecture/troubleshooting → Task 6.
- GitHub description/topics/secret scanning/push protection → Task 7.
- Final verification and push to `main` → Task 8.

**Step scan:** Each Docker/CI step has a concrete command and expected result. README steps name exact sections, image paths, and commands. No "TBD" or "handle edge cases" steps.

**Type consistency:** Image names, ports (`8000`/`3000`), service names (`backend`/`web`), build arg (`API_PROXY_TARGET=http://backend:8000`), workflow filename (`ci.yml`), job names (`backend`, `web`, `e2e`, `docker`), and screenshot paths are used consistently across tasks.

**Review Focus mapping:**
- Missing `.env` → Task 3 Step 6 and Task 6 troubleshooting.
- Empty API key → Task 3 Step 5 and CI `docker` job.
- Standalone static assets → Task 3 Step 4 and CI `docker` job.
- Proxy target → Task 3 Step 4 and CI `docker` job.
- CI e2e isolation → Task 4 `e2e` job and Task 8 Step 3.

**Proportion:** The plan is mostly config files that the implementer cannot infer (Dockerfiles, Compose, CI) plus exact verification commands. README copy is described by section and required content rather than full prose.

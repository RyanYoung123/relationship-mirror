import type { Page } from "@playwright/test";
import { expect, test } from "./base";
import {
  crisisResponse,
  fillAndSubmit,
  mockApi,
  needsRelationshipResponse,
  needsRevisionResponse,
  okResponse,
  stopLossResponse,
} from "./fixtures";

type Timeline = Record<string, number>;

const TRACKED_TEST_IDS = {
  line1: "empathy-line-1",
  line2: "empathy-line-2",
  line3: "empathy-line-3",
  result: "result-view",
  relationship: "relationship-picker",
  stopLoss: "stop-loss-view",
  error: "error-view",
} as const;

async function trackTimeline(page: Page): Promise<void> {
  await page.addInitScript((tracked) => {
    const target = window as unknown as { __timeline?: Timeline };
    const timeline: Timeline = {};
    target.__timeline = timeline;

    const record = (): void => {
      for (const [key, testId] of Object.entries(tracked)) {
        if (
          timeline[key] === undefined &&
          document.querySelector(`[data-testid="${testId}"]`)
        ) {
          timeline[key] = performance.now();
        }
      }
    };

    const start = (): void => {
      new MutationObserver(record).observe(document.body, {
        childList: true,
        subtree: true,
      });
      record();
    };

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", start);
    } else {
      start();
    }
  }, TRACKED_TEST_IDS);
}

async function readTimeline(page: Page): Promise<Timeline> {
  return page.evaluate(
    () =>
      (window as unknown as { __timeline?: Timeline }).__timeline ?? {},
  );
}

function expectInterval(
  timeline: Timeline,
  earlier: string,
  later: string,
  minimum: number,
  maximum: number,
): void {
  const start = timeline[earlier];
  const end = timeline[later];
  if (start === undefined || end === undefined) {
    throw new Error(`Missing timeline entry: ${earlier} -> ${later}`);
  }
  expect(end - start).toBeGreaterThanOrEqual(minimum);
  expect(end - start).toBeLessThanOrEqual(maximum);
}

function expectAtLeast(timeline: Timeline, earlier: string, later: string, minimum: number): void {
  const start = timeline[earlier];
  const end = timeline[later];
  if (start === undefined || end === undefined) {
    throw new Error(`Missing timeline entry: ${earlier} -> ${later}`);
  }
  expect(end - start).toBeGreaterThanOrEqual(minimum);
}

async function startAnalysis(page: Page): Promise<void> {
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");
  await page.getByTestId("submit-button").click();
}

test("三句加载时间轴：第二句停留 2 秒，第三句从 3.5 秒开始，结果不早于 4.5 秒", async ({
  page,
}) => {
  await trackTimeline(page);
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    await route.fulfill({ json: okResponse });
  });

  await startAnalysis(page);

  await expect(page.getByTestId("empathy-line-1")).toHaveText(
    "我看到了你的委屈。",
  );
  await expect(page.getByTestId("empathy-line-3")).toHaveCount(0);

  await expect(page.getByTestId("empathy-line-2")).toHaveText(
    "现在，让我们看看，除了你的推测，那些可观察的事实是什么。",
  );
  await expect(page.getByTestId("empathy-line-1")).toHaveCount(0);

  await expect(page.getByTestId("empathy-line-3")).toBeVisible();
  await expect(page.getByTestId("empathy-line-2")).toHaveCount(0);
  await expect(page.getByTestId("empathy-line-3")).toContainText(
    "正在整理事实与推演",
  );

  await expect(page.getByTestId("result-view")).toBeVisible({
    timeout: 8_000,
  });

  const timeline = await readTimeline(page);
  expectInterval(timeline, "line1", "line2", 1_300, 1_800);
  expectInterval(timeline, "line2", "line3", 1_800, 2_300);
  expectAtLeast(timeline, "line1", "result", 4_400);

  await expect(page.getByText("Loading")).toHaveCount(0);
  await expect(page.locator('[role="progressbar"]')).toHaveCount(0);
});

test("接口 6 秒返回时第三句持续到 6 秒，不提前进入结果页", async ({
  page,
}) => {
  await trackTimeline(page);
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 6000));
    await route.fulfill({ json: okResponse });
  });

  await startAnalysis(page);

  await expect(page.getByTestId("empathy-line-3")).toBeVisible();
  await page.waitForTimeout(1_000);
  await expect(page.getByTestId("result-view")).toHaveCount(0);
  await expect(page.getByTestId("empathy-line-3")).toBeVisible();

  await expect(page.getByTestId("result-view")).toBeVisible({
    timeout: 8_000,
  });

  const timeline = await readTimeline(page);
  expectAtLeast(timeline, "line3", "result", 2_300);
  expectAtLeast(timeline, "line1", "result", 5_900);
});

test("减弱动效时仍按 1.5 秒、3.5 秒与 4.5 秒切换", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await trackTimeline(page);
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) =>
    route.fulfill({ json: okResponse }),
  );

  await startAnalysis(page);

  await expect(page.getByTestId("empathy-line-1")).toBeVisible();
  await expect(page.getByTestId("empathy-line-2")).toBeVisible();
  await expect(page.getByTestId("empathy-line-3")).toBeVisible();
  await expect(page.getByTestId("result-view")).toBeVisible({
    timeout: 8_000,
  });

  const timeline = await readTimeline(page);
  expectInterval(timeline, "line1", "line2", 1_300, 1_800);
  expectInterval(timeline, "line2", "line3", 1_800, 2_300);
  expectAtLeast(timeline, "line1", "result", 4_400);
});

test("分析接口返回 needs_relationship 时仍等满 4.5 秒", async ({ page }) => {
  await trackTimeline(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: needsRelationshipResponse,
  });

  await startAnalysis(page);

  await expect(page.getByTestId("relationship-picker")).toBeVisible({
    timeout: 8_000,
  });
  const timeline = await readTimeline(page);
  expectAtLeast(timeline, "line1", "relationship", 4_400);
});

test("分析接口返回 stop_loss 时仍等满 4.5 秒", async ({ page }) => {
  await trackTimeline(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: stopLossResponse,
  });

  await startAnalysis(page);

  await expect(page.getByTestId("stop-loss-view")).toBeVisible({
    timeout: 8_000,
  });
  const timeline = await readTimeline(page);
  expectAtLeast(timeline, "line1", "stopLoss", 4_400);
});

test("分析接口失败时仍等满 4.5 秒再显示错误页", async ({ page }) => {
  await trackTimeline(page);
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) =>
    route.fulfill({ status: 500, json: { message: "分析暂时失败" } }),
  );

  await startAnalysis(page);

  await expect(page.getByTestId("error-view")).toBeVisible({ timeout: 8_000 });
  const timeline = await readTimeline(page);
  expectAtLeast(timeline, "line1", "error", 4_400);
});

test("预检需要修正时不播放情绪过渡", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: needsRevisionResponse }),
  );
  await page.goto("/");
  await page.getByTestId("facts-field").fill("他故意不理我");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("intake-notice")).toBeVisible();
  await expect(page.getByTestId("empathy-transition")).toHaveCount(0);
});

test("危机短路时不播放情绪过渡", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: crisisResponse }),
  );
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我不想活了");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("safety-view")).toBeVisible();
  await expect(page.getByTestId("empathy-transition")).toHaveCount(0);
});

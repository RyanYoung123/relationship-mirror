import { expect, test } from "@playwright/test";
import { crisisResponse, needsRevisionResponse, okResponse } from "./fixtures";

test("提交后按顺序播放两句微文案且至少 1.5 秒", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) =>
    route.fulfill({ json: okResponse }),
  );
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");

  const startedAt = Date.now();
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("empathy-transition")).toBeVisible();
  await expect(page.getByTestId("empathy-line-1")).toHaveText(
    "我看到了你的委屈。",
  );
  await expect(page.getByTestId("empathy-line-2")).toHaveCount(0);

  await expect(page.getByTestId("empathy-line-2")).toBeVisible();
  await expect(page.getByTestId("empathy-line-1")).toHaveCount(0);
  await expect(page.getByTestId("empathy-line-2")).toHaveText(
    "现在，让我们看看，除了你的推测，那些可观察的事实是什么。",
  );

  await expect(page.getByTestId("result-view")).toBeVisible();
  expect(Date.now() - startedAt).toBeGreaterThanOrEqual(1450);

  await expect(page.getByText("Loading")).toHaveCount(0);
  await expect(page.locator('[role="progressbar"]')).toHaveCount(0);
});

test("慢响应在 2 秒后收束为中性等待且无 Spinner", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.fulfill({ json: okResponse });
  });
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();

  await page.waitForTimeout(2100);

  await expect(page.getByTestId("waiting-state")).toBeVisible();
  await expect(page.getByTestId("empathy-line-1")).toHaveCount(0);
  await expect(page.getByTestId("empathy-line-2")).toHaveCount(0);
  await expect(page.getByText("Loading")).toHaveCount(0);
  await expect(page.locator('[role="progressbar"]')).toHaveCount(0);

  await expect(page.getByTestId("result-view")).toBeVisible({ timeout: 5000 });
});

test("减弱动效时仍按时间点切换两句文案", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) =>
    route.fulfill({ json: okResponse }),
  );
  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("empathy-line-1")).toBeVisible();
  await expect(page.getByTestId("empathy-line-2")).toBeVisible();
  await expect(page.getByTestId("empathy-line-1")).toHaveCount(0);
  await expect(page.getByTestId("result-view")).toBeVisible();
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

import { expect, test } from "./base";
import { fillAndSubmit, okResponse } from "./fixtures";

const RESULT_KEY = "mirror:last-result";
const SPLASH_KEY = "mirror:splash-seen";

test("输入页重置清空内容并保留 Splash 标记", async ({ page }) => {
  let analyzeCalls = 0;
  let rematchCalls = 0;
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: okResponse });
  });
  await page.route("**/api/anchors/rematch", (route) => {
    rematchCalls += 1;
    return route.fulfill({ json: okResponse });
  });

  await page.goto("/");
  await page.evaluate(
    (key) => sessionStorage.setItem(key, JSON.stringify({ stale: true })),
    RESULT_KEY,
  );
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");

  await expect(page.getByTestId("reset-control")).toBeVisible();
  await page.getByTestId("reset-control").click();

  await expect(page.getByTestId("intake-form")).toBeVisible();
  await expect(page.getByTestId("facts-field")).toHaveValue("");
  await expect(page.getByTestId("thoughts-field")).toHaveValue("");
  expect(await page.evaluate((key) => sessionStorage.getItem(key), RESULT_KEY)).toBeNull();
  expect(await page.evaluate((key) => sessionStorage.getItem(key), SPLASH_KEY)).toBe(
    "1",
  );
  expect(analyzeCalls).toBe(0);
  expect(rematchCalls).toBe(0);
});

test("结果页重置回到输入页，只保留三个主出口并保留 Splash 标记", async ({
  page,
}) => {
  let analyzeCalls = 0;
  let rematchCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: okResponse });
  });
  await page.route("**/api/anchors/rematch", (route) => {
    rematchCalls += 1;
    return route.fulfill({ json: okResponse });
  });

  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible({ timeout: 8_000 });

  await expect(page.getByTestId("result-actions").getByRole("button")).toHaveCount(
    3,
  );
  await expect(page.getByTestId("reset-control")).toBeVisible();
  expect(await page.evaluate((key) => sessionStorage.getItem(key), RESULT_KEY)).not.toBeNull();

  await page.getByTestId("reset-control").click();

  await expect(page.getByTestId("intake-form")).toBeVisible();
  await expect(page.getByTestId("facts-field")).toHaveValue("");
  await expect(page.getByTestId("thoughts-field")).toHaveValue("");
  expect(await page.evaluate((key) => sessionStorage.getItem(key), RESULT_KEY)).toBeNull();
  expect(await page.evaluate((key) => sessionStorage.getItem(key), SPLASH_KEY)).toBe(
    "1",
  );
  expect(analyzeCalls).toBe(1);
  expect(rematchCalls).toBe(0);
});

test("刷新后不恢复结果，并清除 mirror:last-result", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: okResponse });
  });

  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible({ timeout: 8_000 });
  expect(await page.evaluate((key) => sessionStorage.getItem(key), RESULT_KEY)).not.toBeNull();

  await page.reload();

  await expect(page.getByTestId("intake-form")).toBeVisible();
  await expect(page.getByTestId("result-view")).toHaveCount(0);
  expect(await page.evaluate((key) => sessionStorage.getItem(key), RESULT_KEY)).toBeNull();
  expect(await page.evaluate((key) => sessionStorage.getItem(key), SPLASH_KEY)).toBe(
    "1",
  );
  expect(analyzeCalls).toBe(1);
});

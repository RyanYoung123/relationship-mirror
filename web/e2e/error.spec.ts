import { expect, test } from "@playwright/test";
import { okResponse } from "./fixtures";

test("502 显示重试且不展示部分结果", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    calls += 1;
    return calls === 1
      ? route.fulfill({
          status: 502,
          json: {
            status: "error",
            code: "pipeline_failed",
            message: "分析暂时失败，请重试。",
            retryable: true,
          },
        })
      : route.fulfill({ json: okResponse });
  });
  await page.goto("/");

  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("error-view")).toContainText(
    "分析暂时失败，请重试。",
  );
  await expect(page.getByTestId("facts-list")).toHaveCount(0);
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);

  await page.getByRole("button", { name: "重试" }).click();

  await expect(page.getByTestId("result-view")).toBeVisible();
  expect(calls).toBe(2);
});

test("网络错误也可重试", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => route.abort("failed"));
  await page.goto("/");

  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("error-view")).toContainText("网络连接失败");
  await expect(page.getByRole("button", { name: "重试" })).toBeVisible();

  await page.getByRole("button", { name: "返回输入" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
});

test("余额不足等不可重试错误只给返回输入", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) =>
    route.fulfill({
      status: 502,
      json: {
        status: "error",
        code: "llm_insufficient_balance",
        message: "模型账户余额不足或额度已用尽，请充值或更换模型后重试。",
        retryable: false,
      },
    }),
  );
  await page.goto("/");

  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("error-view")).toContainText("余额不足");
  await expect(page.getByRole("button", { name: "重试" })).toHaveCount(0);
  await page.getByRole("button", { name: "返回输入" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
});

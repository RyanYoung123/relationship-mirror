import { expect, test } from "@playwright/test";
import { crisisResponse, mockApi, okResponse, stopLossResponse } from "./fixtures";

test("危机页显示热线且没有继续分析入口", async ({ page }) => {
  await mockApi(page, { validate: crisisResponse });
  await page.goto("/");

  await page.getByTestId("facts-field").fill("我不想活了");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("safety-view")).toContainText("12356");
  await expect(page.getByTestId("safety-view")).toContainText("010-82951332");
  await expect(
    page.getByRole("button", { name: "继续分析" }),
  ).toHaveCount(0);
  await expect(page.getByTestId("facts-list")).toHaveCount(0);
  await expect(
    page.locator('[data-testid^="perspective-"]'),
  ).toHaveCount(0);
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});

test("连续三次相似提交触发止损并只给两个出口", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({
      json: analyzeCalls < 3 ? okResponse : stopLossResponse,
    });
  });

  const facts = "我发了三条消息，对方没有回复";
  const thoughts = "我觉得他不在乎我";

  await page.goto("/");

  for (let attempt = 0; attempt < 2; attempt += 1) {
    await page.getByTestId("facts-field").fill(facts);
    await page.getByTestId("thoughts-field").fill(thoughts);
    await page.getByTestId("submit-button").click();
    await expect(page.getByTestId("result-view")).toBeVisible();
    await page.getByRole("button", { name: "补充信息" }).click();
    await expect(page.getByTestId("intake-form")).toBeVisible();
  }

  await page.getByTestId("facts-field").fill(facts);
  await page.getByTestId("thoughts-field").fill(thoughts);
  await page.getByTestId("submit-button").click();

  const stopLoss = page.getByTestId("stop-loss-view");
  await expect(stopLoss).toBeVisible();
  await expect(stopLoss).toContainText(stopLossResponse.message);
  await expect(stopLoss.getByRole("button")).toHaveCount(2);
  await expect(
    page.getByRole("button", { name: "把这个问题问出来（回顾行动卡）" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "暂时放下" }),
  ).toBeVisible();
  await expect(page.getByTestId("empathy-transition")).toHaveCount(0);

  await page
    .getByRole("button", { name: "把这个问题问出来（回顾行动卡）" })
    .click();
  await expect(page.getByText(stopLossResponse.previous_action)).toBeVisible();

  await page.getByRole("button", { name: "暂时放下" }).click();

  await expect(page.getByTestId("intake-form")).toBeVisible();
  expect(
    await page.evaluate(() => sessionStorage.getItem("mirror:last-result")),
  ).toBeNull();
  expect(analyzeCalls).toBe(3);
});

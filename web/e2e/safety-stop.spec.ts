import { expect, test } from "@playwright/test";
import {
  crisisResponse,
  fillAndSubmit,
  mockApi,
  stopLossResponse,
} from "./fixtures";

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

test("止损页只有两个按钮并能回显上一轮问题", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: stopLossResponse,
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("stop-loss-view")).toContainText(
    "你已经围绕这件事分析了三次",
  );
  await expect(
    page.getByTestId("stop-loss-view").getByRole("button"),
  ).toHaveCount(2);

  await page.getByRole("button", { name: "把这个问题问出来" }).click();
  await expect(page.getByText(stopLossResponse.previous_action)).toBeVisible();
});

test("暂时放下回到输入页", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: stopLossResponse,
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await page.getByRole("button", { name: "暂时放下" }).click();

  await expect(page.getByTestId("intake-form")).toBeVisible();
});

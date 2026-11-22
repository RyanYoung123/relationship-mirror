import { expect, test } from "./base";
import { okResponse } from "./fixtures";

test("完整主路径", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({
      json:
        analyzeCalls === 1
          ? okResponse
          : { ...okResponse, analysis_id: "an_2" },
    });
  });
  await page.goto("/");

  await page
    .getByTestId("facts-field")
    .fill("我发了三条消息，对方 6 小时没有回复");
  await page.getByTestId("thoughts-field").fill("我觉得他不在乎我");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("result-view")).toBeVisible();
  await expect(page.getByTestId("fact-row-E-001")).toBeVisible();

  await page.getByTestId("anchor-index-trigger").click();
  await expect(page.getByTestId("anchor-index-panel")).toContainText(
    "@林间有风",
  );
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "补充信息" }).click();
  await page.getByTestId("facts-field").fill("我们昨天一起吃饭");
  await page.getByTestId("thoughts-field").fill("我有点不安");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("result-view")).toBeVisible();
  expect(analyzeCalls).toBe(2);

  await page.getByRole("button", { name: "回到现实" }).click();
  await expect(page.getByTestId("exit-screen")).toBeVisible();
  await page.getByTestId("exit-close").click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
});

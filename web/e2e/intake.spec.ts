import { expect, test } from "@playwright/test";
import { mockApi, needsRevisionResponse, okResponse } from "./fixtures";

test("两个字段互相独立", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" } });
  await page.goto("/");

  await page.getByTestId("facts-field").fill("事实");
  await expect(page.getByTestId("thoughts-field")).toHaveValue("");

  await page.getByTestId("thoughts-field").fill("想法");
  await expect(page.getByTestId("facts-field")).toHaveValue("事实");
});

test("推断提示出现且不调用分析接口", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: needsRevisionResponse }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: okResponse });
  });
  await page.goto("/");

  await page.getByTestId("facts-field").fill("他故意不理我");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("intake-notice")).toContainText("‘故意’是推断");
  expect(analyzeCalls).toBe(0);
});

test("空白事实显示固定提示", async ({ page }) => {
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({
      json: {
        status: "empty_facts",
        message: "请至少描述一个对方的具体行为或语言，否则分析将没有依据。",
      },
    }),
  );
  await page.goto("/");

  await page.getByTestId("thoughts-field").fill("我很难受");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("intake-notice")).toHaveText(
    "请至少描述一个对方的具体行为或语言，否则分析将没有依据。",
  );
});

test("合法输入进入分析中状态", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: okResponse,
  });
  await page.goto("/");

  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("result-view")).toBeVisible();
});

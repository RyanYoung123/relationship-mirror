import { expect, test } from "./base";
import {
  fillAndSubmit,
  okResponse,
  openResult,
} from "./fixtures";

test("结果页没有自由输入且只有三个出口", async ({ page }) => {
  await openResult(page);

  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);
  const actions = page.getByTestId("result-actions");
  await expect(actions.getByRole("button")).toHaveCount(3);
  await expect(actions.getByRole("button", { name: "再看一遍" })).toBeVisible();
  await expect(actions.getByRole("button", { name: "补充信息" })).toBeVisible();
  await expect(actions.getByRole("button", { name: "回到现实" })).toBeVisible();
});

test("补充信息发起只含新字段的独立分析", async ({ page }) => {
  const bodies: unknown[] = [];
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", async (route) => {
    bodies.push(route.request().postDataJSON());
    return route.fulfill({
      json:
        bodies.length === 1
          ? okResponse
          : {
              ...okResponse,
              analysis_id: "an_2",
              action: { ...okResponse.action, text: "新的行动问题" },
            },
    });
  });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible();

  await page.getByRole("button", { name: "补充信息" }).click();
  await expect(page.getByTestId("intake-form")).toBeVisible();
  await expect(page.getByTestId("facts-field")).toHaveValue("");

  await page.getByTestId("facts-field").fill("我们昨天一起吃饭");
  await page.getByTestId("thoughts-field").fill("我有点不安");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("action-card")).toContainText("新的行动问题");
  expect(bodies[1]).toEqual({
    facts: "我们昨天一起吃饭",
    thoughts: "我有点不安",
  });
});

test("再看一遍把焦点移回结果标题", async ({ page }) => {
  await openResult(page);

  await page.getByRole("button", { name: "再看一遍" }).click();

  await expect(page.getByTestId("result-heading")).toBeFocused();
});

test("回到现实清空结果与会话存储", async ({ page }) => {
  await openResult(page);
  expect(
    await page.evaluate(() => sessionStorage.getItem("mirror:last-result")),
  ).not.toBeNull();

  await page.getByRole("button", { name: "回到现实" }).click();
  await expect(page.getByTestId("exit-screen")).toBeVisible();
  await page.getByTestId("exit-close").click();

  await expect(page.getByTestId("intake-form")).toBeVisible();
  expect(
    await page.evaluate(() => sessionStorage.getItem("mirror:last-result")),
  ).toBeNull();
});

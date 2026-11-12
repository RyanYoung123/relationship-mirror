import { expect, test } from "@playwright/test";
import { fillAndSubmit, mockApi, okResponse } from "./fixtures";

test("结果页渲染事实、视角、边界声明与行动", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("fact-row-E-001")).toContainText(
    "对方 6 小时未回复",
  );
  await expect(page.getByTestId("fact-row-E-002")).toContainText(
    "此前对话正常",
  );
  await expect(page.getByTestId("perspective-P-001")).toContainText(
    "对方可能只是忙于其他事情",
  );
  await expect(
    page.getByText("这是基于有限信息的推演，不是事实。"),
  ).toHaveCount(3);
  await expect(page.getByTestId("action-card")).toContainText(
    "你看到消息的时候，当时在忙什么？",
  );
});

test("事实与解读分栏渲染", async ({ page }) => {
  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("facts-list")).toBeVisible();
  await expect(page.getByTestId("perspectives-list")).toBeVisible();
});

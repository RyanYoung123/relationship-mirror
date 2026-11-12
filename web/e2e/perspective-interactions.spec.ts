import { expect, test } from "@playwright/test";
import { openResult } from "./fixtures";

test("无据视角默认折叠，点击后才显示正文", async ({ page }) => {
  await openResult(page);

  await expect(page.getByTestId("perspective-body-P-002")).toBeHidden();
  await expect(
    page.getByText("有一点在你的描述中没有直接的事实依据"),
  ).toBeVisible();

  await page.getByText("有一点在你的描述中没有直接的事实依据").click();
  await expect(page.getByTestId("perspective-body-P-002")).toBeVisible();
});

test("低置信度视角默认折叠且边界声明始终可见", async ({ page }) => {
  await openResult(page);

  await expect(page.getByTestId("perspective-body-P-003")).toBeHidden();
  await expect(
    page
      .getByTestId("perspective-P-003")
      .getByText("这是基于有限信息的推演，不是事实。"),
  ).toBeVisible();

  await page.getByText("展开低置信度推演").click();
  await expect(page.getByTestId("perspective-body-P-003")).toBeVisible();
});

test("点击视角高亮对应事实", async ({ page }) => {
  await openResult(page);

  await page.getByTestId("perspective-P-001").click();

  await expect(page.locator('[data-highlighted="true"]')).toHaveCount(2);
  await expect(page.getByTestId("fact-row-E-001")).toHaveAttribute(
    "data-highlighted",
    "true",
  );
  await expect(page.getByTestId("fact-row-E-002")).toHaveAttribute(
    "data-highlighted",
    "true",
  );
  await expect(page.getByTestId("fact-row-E-003")).toHaveAttribute(
    "data-highlighted",
    "false",
  );
});

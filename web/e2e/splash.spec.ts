import { expect, test } from "@playwright/test";

const SPLASH_KEY = "mirror:splash-seen";

test("Splash 时间轴与会话内不重播", async ({ page }) => {
  await page.goto("/");

  const splash = page.getByTestId("splash-screen");
  await expect(splash).toBeVisible();
  await expect(page.getByTestId("splash-logo")).toContainText("照见 MIRROR");

  await page.waitForTimeout(500);
  await expect(page.getByTestId("splash-logo")).toBeVisible();

  await page.waitForTimeout(1000);
  await expect(page.getByTestId("splash-copy")).toBeVisible();
  await expect(page.getByTestId("splash-copy")).toContainText(
    "人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。",
  );

  await page.waitForTimeout(1000);
  await expect(splash).toHaveCount(0);
  await expect(page.getByTestId("facts-field")).toBeEditable();
  expect(
    await page.evaluate((key) => sessionStorage.getItem(key), SPLASH_KEY),
  ).toBe("1");

  await page.reload();
  await expect(page.getByTestId("splash-screen")).toHaveCount(0);
  await expect(page.getByTestId("facts-field")).toBeEditable();
});

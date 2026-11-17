import { expect, test } from "./base";
import { DISCLAIMER } from "./fixtures";

test("常驻声明在输入页可见", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByTestId("disclaimer")).toBeVisible();
  await expect(page.getByTestId("disclaimer")).toHaveText(DISCLAIMER);
});

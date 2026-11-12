import { expect, test } from "@playwright/test";
import { DISCLAIMER } from "./fixtures";

const HERO_COPY =
  "人在冲突中，很容易把恐惧当成事实。把发生的事和你的想法分开，我们一起来理清它。";

test("首页接纳文案与禁用词检查", async ({ page }) => {
  await page.goto("/");

  const hero = page.getByTestId("hero-reception");
  await expect(hero).toBeVisible();
  await expect(hero).toHaveText(HERO_COPY);

  const sizes = await page.evaluate(() => {
    const heroElement = document.querySelector('[data-testid="hero-reception"]');
    const headingElement = document.querySelector("h1");
    return {
      hero: parseFloat(getComputedStyle(heroElement as Element).fontSize),
      heading: parseFloat(getComputedStyle(headingElement as Element).fontSize),
    };
  });
  expect(sizes.hero).toBeLessThan(sizes.heading);

  const mainText = await page.locator("main").innerText();
  for (const word of ["陪伴", "树洞", "懂你", "倾听", "陪你"]) {
    expect(mainText).not.toContain(word);
  }

  await expect(page.getByTestId("disclaimer")).toHaveText(DISCLAIMER);
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});

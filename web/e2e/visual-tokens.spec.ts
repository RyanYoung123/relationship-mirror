import { expect, test } from "./base";
import { openResult } from "./fixtures";

test("全局视觉令牌符合极简报告纸规范", async ({ page }) => {
  await page.goto("/");

  const bodyStyles = await page.locator("body").evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      background: style.backgroundColor,
      color: style.color,
      lineHeight: style.lineHeight,
      fontSize: style.fontSize,
      backgroundImage: style.backgroundImage,
    };
  });

  expect(bodyStyles.background).toBe("rgb(247, 246, 243)");
  expect(bodyStyles.color).toBe("rgb(45, 45, 45)");
  expect(
    parseFloat(bodyStyles.lineHeight) / parseFloat(bodyStyles.fontSize),
  ).toBeCloseTo(1.8, 2);
  expect(bodyStyles.backgroundImage).toBe("none");

  const headingFont = await page
    .locator("h1")
    .first()
    .evaluate((element) => getComputedStyle(element).fontFamily);
  expect(headingFont.toLowerCase()).toContain("serif");

  const intake = page.getByTestId("intake-form");
  const cardStyles = await intake.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      radius: style.borderRadius,
      shadow: style.boxShadow,
      backgroundImage: style.backgroundImage,
    };
  });

  expect(parseFloat(cardStyles.radius)).toBeLessThanOrEqual(8);
  expect(cardStyles.shadow).toBe("none");
  expect(cardStyles.backgroundImage).toBe("none");

  const textareaRadius = await page
    .getByTestId("facts-field")
    .evaluate((element) => parseFloat(getComputedStyle(element).borderRadius));
  expect(textareaRadius).toBeLessThanOrEqual(8);

  const buttonRadius = await page
    .getByTestId("submit-button")
    .evaluate((element) => parseFloat(getComputedStyle(element).borderRadius));
  expect(buttonRadius).toBeLessThanOrEqual(8);
});

test("字体、底部留白与动效令牌保持克制", async ({ page }) => {
  await openResult(page);

  const tokens = await page.evaluate(() => {
    const root = getComputedStyle(document.documentElement);
    const shell = document.querySelector<HTMLElement>(".app-shell");
    const factId = document.querySelector<HTMLElement>(".fact-id");
    return {
      mono: root.getPropertyValue("--font-mono").trim(),
      motion: root.getPropertyValue("--motion-ui").trim(),
      easing: root.getPropertyValue("--ease-ui").trim(),
      bottomPadding: shell
        ? parseFloat(getComputedStyle(shell).paddingBottom)
        : 0,
      factFont: factId ? getComputedStyle(factId).fontFamily : "",
    };
  });

  expect(tokens.mono).toContain("JetBrains Mono");
  expect(tokens.factFont).toContain("JetBrains Mono");
  expect(["350ms", ".35s"]).toContain(tokens.motion);
  expect(tokens.easing).toBe("ease-out");
  expect(tokens.easing).not.toContain("linear");
  expect(tokens.easing).not.toContain("bounce");
  expect(tokens.bottomPadding).toBeGreaterThanOrEqual(40);
});

import { expect, test } from "./base";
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

test("事实高亮使用下划线微交互且无弹窗", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("perspective-P-001").click();

  const row = page.getByTestId("fact-row-E-001");
  await expect(row).toHaveAttribute("data-highlighted", "true");

  const pseudo = await row.evaluate((element) => {
    const style = getComputedStyle(element, "::after");
    return {
      content: style.content,
      duration: style.transitionDuration,
    };
  });

  expect(pseudo.content).not.toBe("none");
  expect(parseFloat(pseudo.duration)).toBeGreaterThanOrEqual(0.2);
  expect(parseFloat(pseudo.duration)).toBeLessThanOrEqual(0.3);
  await expect(page.locator('[role="dialog"]')).toHaveCount(0);
});

test("事实呈现浅灰等宽证据 Chip", async ({ page }) => {
  await openResult(page);

  const chip = page.getByTestId("fact-row-E-001").locator(".fact-chip");
  await expect(chip).toBeVisible();

  const styles = await chip.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      background: style.backgroundColor,
      display: style.display,
    };
  });
  expect(styles.background).not.toBe("rgba(0, 0, 0, 0)");
  expect(styles.display).toContain("flex");

  const font = await page
    .getByTestId("fact-row-E-001")
    .locator(".fact-id")
    .evaluate((element) => getComputedStyle(element).fontFamily);
  expect(font).toContain("JetBrains Mono");
  await expect(
    page.getByTestId("fact-row-E-001").locator(".fact-bracket").first(),
  ).toHaveText("[");
});

test("无据解读使用虚线低透明度降级且无红色警告", async ({ page }) => {
  await openResult(page);

  const unsupported = page.getByTestId("perspective-P-002");
  await expect(unsupported).toHaveClass(/is-unsupported/);

  const styles = await unsupported.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      borderStyle: style.borderTopStyle,
      opacity: Number(style.opacity),
      color: style.color,
    };
  });
  expect(styles.borderStyle).toBe("dashed");
  expect(styles.opacity).toBeLessThanOrEqual(0.7);
  expect(styles.color).not.toBe("rgb(122, 90, 68)");
  await expect(unsupported.getByRole("alert")).toHaveCount(0);

  const hint = unsupported.locator(".unsupported-hint-icon");
  await expect(hint).toHaveText("(?)");
  await expect(hint).toHaveAttribute("aria-hidden", "true");
  await expect(hint).toHaveAttribute(
    "title",
    "有一点在你的描述中没有直接的事实依据",
  );
});

test("点击解读绘制证据连线并在 viewport 调整后重算", async ({ page }) => {
  await openResult(page);
  await expect(page.getByTestId("evidence-connection")).toHaveCount(0);

  await page.getByTestId("perspective-P-001").click();
  const connection = page.getByTestId("evidence-connection");
  await expect(connection).toBeVisible();
  await expect(connection).toHaveAttribute("aria-hidden", "true");
  await expect(connection.locator("path")).toHaveCount(2);
  await expect(connection).toHaveCSS("pointer-events", "none");
  expect(Number(await connection.evaluate((element) => getComputedStyle(element).opacity))).toBeLessThanOrEqual(0.4);

  const before = await connection.getAttribute("viewBox");
  const beforePaths = await connection.locator("path").evaluateAll((paths) =>
    paths.map((path) => path.getAttribute("d")),
  );

  await page.setViewportSize({ width: 390, height: 844 });

  await expect
    .poll(async () => connection.getAttribute("viewBox"))
    .not.toBe(before);
  const afterPaths = await connection.locator("path").evaluateAll((paths) =>
    paths.map((path) => path.getAttribute("d")),
  );
  expect(afterPaths).not.toEqual(beforePaths);
  await expect(page.locator('[role="dialog"]')).toHaveCount(0);

  await page.getByTestId("perspective-P-002").click();
  await expect(connection.locator("path")).toHaveCount(0);
});

test("减弱动效时连线仍可读但不执行绘制动画", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openResult(page);
  await page.getByTestId("perspective-P-001").click();

  const connection = page.getByTestId("evidence-connection");
  await expect(connection.locator("path")).toHaveCount(2);
  const dashoffset = await connection.locator("path").first().evaluate(
    (element) => getComputedStyle(element).strokeDashoffset,
  );
  expect(parseFloat(dashoffset)).toBe(0);
});

test("减弱动效时保留下划线但取消过渡", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openResult(page);
  await page.getByTestId("perspective-P-001").click();

  const duration = await page
    .getByTestId("fact-row-E-001")
    .evaluate((element) =>
      parseFloat(getComputedStyle(element, "::after").transitionDuration),
    );

  expect(duration).toBe(0);
});

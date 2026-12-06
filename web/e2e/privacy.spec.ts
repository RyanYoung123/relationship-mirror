import { expect, test } from "./base";

const STATEMENTS = [
  "不保存输入：您的倾诉仅用于本次分析，从不存储。",
  "刷新即焚：分析结果仅在当前会话有效，关闭即销毁。",
  "索引与跳转：答主经历来自知乎索引，点击将跳转至知乎原帖阅读。",
];

test("隐私说明展示三条固定声明且只有一个关闭按钮", async ({ page }) => {
  await page.goto("/");

  const trigger = page.getByTestId("privacy-open");
  await expect(trigger).toBeVisible();
  await trigger.click();

  const dialog = page.getByTestId("privacy-dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog).toHaveAttribute("role", "dialog");
  await expect(dialog).toHaveAttribute("aria-modal", "true");
  await expect(dialog).toContainText("数据与隐私说明");

  const items = page.getByTestId("privacy-list").locator("li");
  await expect(items).toHaveCount(3);
  for (const [index, statement] of STATEMENTS.entries()) {
    await expect(items.nth(index)).toHaveText(statement);
  }

  await expect(dialog.getByRole("button")).toHaveCount(1);
  await expect(page.getByTestId("privacy-close")).toHaveText("我知道了");

  const backdrop = page.getByTestId("privacy-backdrop");
  const blur = await backdrop.evaluate((element) => {
    const style = getComputedStyle(element);
    return (
      style.backdropFilter ||
      (style as CSSStyleDeclaration & { webkitBackdropFilter?: string })
        .webkitBackdropFilter ||
      ""
    );
  });
  expect(blur).toContain("blur(10px)");
});

test("打开时锁定滚动并聚焦关闭按钮，Escape 关闭后恢复", async ({ page }) => {
  await page.goto("/");
  const trigger = page.getByTestId("privacy-open");
  const close = page.getByTestId("privacy-close");

  await trigger.click();
  await expect(page.getByTestId("privacy-dialog")).toBeVisible();
  await expect(close).toBeFocused();
  expect(await page.evaluate(() => document.body.style.overflow)).toBe("hidden");

  await page.keyboard.press("Escape");

  await expect(page.getByTestId("privacy-dialog")).toHaveCount(0);
  await expect(trigger).toBeFocused();
  expect(await page.evaluate(() => document.body.style.overflow)).toBe("");
});

test("关闭隐私说明保留已填内容且不触发分析", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: { status: "ok" } });
  });

  await page.goto("/");
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我很难受");

  await page.getByTestId("privacy-open").click();
  await page.getByTestId("privacy-close").click();

  await expect(page.getByTestId("privacy-dialog")).toHaveCount(0);
  await expect(page.getByTestId("facts-field")).toHaveValue("我发了三条消息");
  await expect(page.getByTestId("thoughts-field")).toHaveValue("我很难受");
  expect(analyzeCalls).toBe(0);
});

test("点击遮罩空白处关闭隐私说明", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("privacy-open").click();
  await expect(page.getByTestId("privacy-dialog")).toBeVisible();

  await page
    .getByTestId("privacy-backdrop")
    .click({ position: { x: 8, y: 8 } });

  await expect(page.getByTestId("privacy-dialog")).toHaveCount(0);
  await expect(page.getByTestId("privacy-open")).toBeFocused();
});

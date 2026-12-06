import fs from "node:fs";
import path from "node:path";
import { test, type Page } from "@playwright/test";

import {
  fillAndSubmit,
  mockApi,
  okResponse,
} from "../e2e/fixtures";

const OUT = path.resolve(__dirname, "../../docs/images");
fs.mkdirSync(OUT, { recursive: true });

async function hideDevOverlay(page: Page) {
  await page.addStyleTag({
    content: "nextjs-portal { display: none !important; }",
  });
}

test("capture ui screenshots", async ({ page }) => {
  // The splash fades itself out 2s after mount. Suppress only those two
  // app timers so the screenshot is not caught mid-fade; the splash is
  // not shown again after the reload below.
  await page.addInitScript(() => {
    const original = window.setTimeout.bind(window);
    (window as unknown as { setTimeout: typeof window.setTimeout }).setTimeout = ((
      handler: TimerHandler,
      timeout?: number,
      ...args: unknown[]
    ) => {
      if (timeout === 2000 || timeout === 2400) {
        return 0;
      }
      return original(handler as TimerHandler, timeout, ...args);
    }) as typeof window.setTimeout;
  });

  await page.goto("/");
  await page.getByTestId("splash-screen").waitFor();
  await page.waitForTimeout(1700);
  await page.evaluate(() => {
    for (const id of ["splash-screen", "splash-logo", "splash-copy"]) {
      const node = document.querySelector<HTMLElement>(`[data-testid="${id}"]`);
      if (node) {
        node.style.opacity = "1";
        node.style.transition = "none";
      }
    }
  });
  await hideDevOverlay(page);
  await page.screenshot({ path: path.join(OUT, "splash.png") });

  await page.evaluate(() => {
    sessionStorage.setItem("mirror:splash-seen", "1");
  });
  await page.reload();
  await page.getByTestId("intake-form").waitFor();
  await page.getByTestId("facts-field").fill("我发了三条消息，对方 6 小时没有回复");
  await page.getByTestId("thoughts-field").fill("我觉得他不在乎我");
  await page.setViewportSize({ width: 1280, height: 1200 });
  await hideDevOverlay(page);
  await page.screenshot({ path: path.join(OUT, "intake.png") });

  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await fillAndSubmit(page);
  await page.getByTestId("result-view").waitFor({ timeout: 15_000 });
  await page.setViewportSize({ width: 1280, height: 1500 });
  await hideDevOverlay(page);
  await page.screenshot({ path: path.join(OUT, "result.png") });

  await page.setViewportSize({ width: 1280, height: 900 });
  await page.getByTestId("anchor-index-trigger").click();
  await page.getByTestId("anchor-index-panel").waitFor();
  await page.waitForTimeout(400);
  await hideDevOverlay(page);
  await page.screenshot({ path: path.join(OUT, "anchors.png") });
});

import { expect, test, type Locator } from "@playwright/test";
import { okResponse, stopLossResponse } from "./fixtures";

const BANNED_WORDS = ["陪伴", "树洞", "懂你", "倾听", "陪你"];

async function expectNoCompanionshipWords(locator: Locator): Promise<void> {
  const text = await locator.innerText();
  for (const word of BANNED_WORDS) {
    expect(text).not.toContain(word);
  }
}

test("首页、过渡态与止损页均无陪伴类词汇", async ({ page }) => {
  let analyzeCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({
      json: analyzeCalls === 1 ? okResponse : stopLossResponse,
    });
  });

  await page.goto("/");
  await expectNoCompanionshipWords(page.locator("main"));
  await expect(page.getByTestId("disclaimer")).toBeVisible();

  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我有点难受");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("empathy-transition")).toBeVisible();
  await expectNoCompanionshipWords(page.getByTestId("empathy-transition"));

  await expect(page.getByTestId("result-view")).toBeVisible();
  await page.getByRole("button", { name: "补充信息" }).click();
  await page.getByTestId("facts-field").fill("我发了三条消息");
  await page.getByTestId("thoughts-field").fill("我有点难受");
  await page.getByTestId("submit-button").click();

  await expect(page.getByTestId("stop-loss-view")).toBeVisible();
  await expectNoCompanionshipWords(page.getByTestId("stop-loss-view"));
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});

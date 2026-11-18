import { expect, test } from "./base";
import { FAREWELLS, easterEggs } from "../lib/farewells";
import type { OkResponse } from "../lib/types";
import { fillAndSubmit, mockApi, okResponse } from "./fixtures";

const socialResponse: OkResponse = {
  ...okResponse,
  analysis_id: "an_social",
  facts: [
    { id: "E-001", fact: "同事抢了我的项目功劳" },
    { id: "E-002", fact: "我在会议上被否定" },
  ],
};

test("ExitScreen 展示场景赠言、彩蛋与关闭", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: socialResponse,
  });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible();

  await page.getByRole("button", { name: "回到现实" }).click();

  const exit = page.getByTestId("exit-screen");
  await expect(exit).toBeVisible();
  await expect(page.getByTestId("exit-close")).toHaveText(
    "我已准备好，去面对现实",
  );
  await expect(page.getByTestId("exit-easter-egg")).toHaveText(
    "如果你觉得现在有些沉重，可以点这里",
  );
  await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);

  const farewell = await page.getByTestId("exit-farewell").innerText();
  expect([...FAREWELLS.social, ...FAREWELLS.general]).toContain(farewell);

  const urlBefore = page.url();
  await page.getByTestId("exit-easter-egg").click();

  await expect(page.getByTestId("exit-tip")).toBeVisible();
  await expect(page.getByTestId("exit-easter-egg")).toHaveCount(0);
  expect(easterEggs).toContain(
    await page.getByTestId("exit-tip").innerText(),
  );
  expect(page.url()).toBe(urlBefore);

  await page.getByTestId("exit-close").click();
  await expect(page.getByTestId("exit-whiteout")).toBeVisible();
  await expect(page.getByTestId("intake-form")).toBeVisible();
  expect(
    await page.evaluate(() => sessionStorage.getItem("mirror:last-result")),
  ).toBeNull();
  expect(
    await page.evaluate(() => sessionStorage.getItem("mirror:splash-seen")),
  ).toBeNull();
});

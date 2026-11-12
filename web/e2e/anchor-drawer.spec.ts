import { expect, test } from "@playwright/test";
import {
  anchorFixture,
  fillAndSubmit,
  mockApi,
  okResponse,
  openResult,
} from "./fixtures";

test("命中锚点的视角显示入口，未命中不显示", async ({ page }) => {
  await openResult(page);

  await expect(page.getByTestId("anchor-trigger-P-003")).toHaveText(
    "有人走过类似的路",
  );
  await expect(page.getByTestId("anchor-trigger-P-001")).toHaveCount(0);
});

test("面板展示原文、出处、授权与固定归属", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();

  const drawer = page.getByTestId("anchor-drawer");
  await expect(drawer).toContainText(anchorFixture.excerpt);
  await expect(drawer).toContainText("@林间有风");
  await expect(drawer).toContainText("1284 赞同");
  await expect(drawer).toContainText(
    "这是 @林间有风 在 2023 年记录的真实经历，不是 AI 的推演",
  );
  await expect(drawer).toContainText("已授权引用");
});

test("面板只有两个出口且未开放咨询时置灰", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();

  const drawer = page.getByTestId("anchor-drawer");
  await expect(drawer.getByRole("link")).toHaveCount(1);
  await expect(
    drawer.getByRole("link", { name: "去原帖看看" }),
  ).toHaveAttribute("href", anchorFixture.source_url);
  await expect(drawer.getByRole("button")).toHaveCount(1);
  await expect(
    drawer.getByRole("button", { name: "向本人提问" }),
  ).toBeDisabled();
  await expect(
    drawer.getByText(/AI 分身|AI 人格|模拟答主|和 TA 聊天/),
  ).toHaveCount(0);
});

test("未授权锚点在客户端也不渲染", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchors: [
        {
          perspective_id: "P-003",
          anchor: { ...anchorFixture, license_status: "unlicensed" },
        },
      ],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-trigger-P-003")).toHaveCount(0);
});

test("Escape 关闭面板", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-trigger-P-003").click();

  await page.keyboard.press("Escape");

  await expect(page.getByTestId("anchor-drawer")).toHaveCount(0);
});

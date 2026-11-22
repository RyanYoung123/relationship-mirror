import { expect, test } from "./base";
import {
  anchorIndexFixture,
  fillAndSubmit,
  getOpenedWindows,
  mockApi,
  okResponse,
  openResult,
  stubWindowOpen,
} from "./fixtures";

const SEARCH_URL =
  "https://www.zhihu.com/search?type=content&q=%E5%86%B7%E6%9A%B4%E5%8A%9B";

test("有索引时显示统一入口，视角卡片不再有旧入口", async ({ page }) => {
  await openResult(page);

  await expect(page.getByTestId("anchor-index-trigger")).toHaveText(
    "有人走过类似的路",
  );
  await expect(page.getByTestId("anchor-trigger-P-003")).toHaveCount(0);
});

test("面板只展示作者、书名号标题、标签与唯一出口", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-index-trigger").click();

  const panel = page.getByTestId("anchor-index-panel");
  await expect(panel).toBeVisible();
  await expect(panel.getByTestId("anchor-index-author").first()).toHaveText(
    "@林间有风",
  );
  await expect(panel.getByTestId("anchor-index-title").first()).toHaveText(
    `《${anchorIndexFixture.question_title}》`,
  );
  await expect(panel.getByTestId("anchor-index-card-0")).toContainText(
    "冷暴力 · 沟通中断",
  );
  await expect(panel.getByTestId("anchor-index-open")).toHaveCount(1);
  await expect(
    panel.getByRole("button", { name: "去知乎看看完整经历" }),
  ).toBeVisible();

  await expect(panel.getByRole("link")).toHaveCount(0);
  await expect(panel).not.toContainText("那段时间我每天盯着手机");
  await expect(panel).not.toContainText("不应出现的正文");
  await expect(panel.getByText(/咨询|AI 分身|模拟答主/)).toHaveCount(0);
});

test("点击出口只打开索引里的原帖", async ({ page }) => {
  await stubWindowOpen(page);
  await openResult(page);
  await page.getByTestId("anchor-index-trigger").click();
  await page.getByTestId("anchor-index-open").click();

  expect(await getOpenedWindows(page)).toEqual([
    [anchorIndexFixture.answer_url, "_blank"],
  ]);
});

test("空索引展示固定直搜文案并打开知乎搜索", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: { ...okResponse, anchor_indexes: [] },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const fallback = page.getByTestId("anchor-index-fallback");
  await expect(fallback).toHaveText(
    "暂时没有找到完全匹配的经历。[去知乎直接搜索‘冷暴力’]",
  );
  await expect(page.getByTestId("anchor-index-trigger")).toHaveCount(0);

  await fallback.click();

  expect(await getOpenedWindows(page)).toEqual([[SEARCH_URL, "_blank"]]);
});

test("没有关键词时直搜默认词", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_keywords: [],
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-index-fallback")).toHaveText(
    "暂时没有找到完全匹配的经历。[去知乎直接搜索‘关系沟通’]",
  );
});

test("Escape 关闭索引面板", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-index-trigger").click();
  await expect(page.getByTestId("anchor-index-panel")).toBeVisible();

  await page.keyboard.press("Escape");

  await expect(page.getByTestId("anchor-index-panel")).toHaveCount(0);
});

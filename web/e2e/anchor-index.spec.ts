import { expect, test } from "./base";
import {
  anchorIndexFixture,
  fillAndSubmit,
  getOpenedWindows,
  mockApi,
  needsRelationshipResult,
  okResponse,
  openResult,
  rematchResponse,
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

test("空态优先使用 used_keyword 而不是 anchor_keywords", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_keywords: ["冷暴力"],
      used_keyword: "同事 抢功",
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const fallback = page.getByTestId("anchor-index-fallback");
  await expect(fallback).toHaveText(
    "暂时没有找到完全匹配的经历。[去知乎直接搜索‘同事 抢功’]",
  );
  await fallback.click();
  expect(await getOpenedWindows(page)).toEqual([
    ["https://www.zhihu.com/search?type=content&q=%E5%90%8C%E4%BA%8B%20%E6%8A%A2%E5%8A%9F", "_blank"],
  ]);
});

test("used_keyword 为 null 时只显示主句且没有搜索入口", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-index-empty")).toHaveText(
    "暂时没有找到完全匹配的经历。",
  );
  await expect(page.getByTestId("anchor-index-fallback")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(0);
});

test("关系缺失时只显示补充关系提示，无直搜", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: needsRelationshipResult,
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-relationship-prompt")).toHaveText(
    "补充关系后再匹配",
  );
  await expect(page.getByTestId("anchor-index-fallback")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(0);
});

test("补充关系后只调用 rematch 并更新索引", async ({ page }) => {
  let analyzeCalls = 0;
  let rematchCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: needsRelationshipResult });
  });
  await page.route("**/api/anchors/rematch", (route) => {
    rematchCalls += 1;
    return route.fulfill({ json: rematchResponse });
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await page.getByTestId("anchor-relationship-prompt").click();
  await page.getByTestId("relationship-option-boyfriend").click();
  await page.getByTestId("relationship-submit").click();

  await expect(page.getByTestId("anchor-index-trigger")).toBeVisible();
  expect(analyzeCalls).toBe(1);
  expect(rematchCalls).toBe(1);
});

test("关系已匹配时仍可修改关系并只调用 rematch", async ({ page }) => {
  let analyzeCalls = 0;
  let rematchCalls = 0;
  await page.route("**/api/intake/validate", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/api/analyses", (route) => {
    analyzeCalls += 1;
    return route.fulfill({ json: okResponse });
  });
  await page.route("**/api/anchors/rematch", (route) => {
    rematchCalls += 1;
    return route.fulfill({ json: rematchResponse });
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await page.getByTestId("anchor-relationship-edit").click();
  await page.getByTestId("relationship-option-boyfriend").click();
  await page.getByTestId("relationship-submit").click();

  await expect(page.getByTestId("anchor-index-trigger")).toBeVisible();
  expect(analyzeCalls).toBe(1);
  expect(rematchCalls).toBe(1);
});

test("Escape 关闭索引面板", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-index-trigger").click();
  await expect(page.getByTestId("anchor-index-panel")).toBeVisible();

  await page.keyboard.press("Escape");

  await expect(page.getByTestId("anchor-index-panel")).toHaveCount(0);
});

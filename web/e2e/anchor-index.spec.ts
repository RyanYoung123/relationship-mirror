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
const TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E4%BA%B2%E5%AF%86%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A";
const WORK_TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E8%81%8C%E5%9C%BA%E6%B2%9F%E9%80%9A%20%E8%BE%B9%E7%95%8C";
const FRIEND_TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E6%9C%8B%E5%8F%8B%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A";
const GENERAL_TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E4%BA%BA%E9%99%85%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A";
const FRIEND_DEBT_TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E6%9C%8B%E5%8F%8B%E5%85%B3%E7%B3%BB%20%E9%87%91%E9%92%B1";
const WORK_CREDIT_TOPIC_URL =
  "https://www.zhihu.com/search?type=content&q=%E8%81%8C%E5%9C%BA%E5%8A%9F%E5%8A%B3%20%E6%B2%9F%E9%80%9A";
const EMPTY_COPY =
  "暂时没有找到完全同频的经历。但真实的答案，往往在知乎的讨论里。";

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

test("锚点面板使用毛玻璃抽屉滑入并带外链箭头", async ({ page }) => {
  await openResult(page);
  await page.getByTestId("anchor-index-trigger").click();

  const panel = page.getByTestId("anchor-index-panel");
  await expect(panel).toBeVisible();

  const panelStyles = await panel.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      animationName: style.animationName,
      duration: parseFloat(style.animationDuration),
      easing: style.animationTimingFunction,
      shadow: style.boxShadow,
    };
  });
  expect(panelStyles.animationName).not.toBe("none");
  expect(panelStyles.duration).toBeGreaterThanOrEqual(0.3);
  expect(panelStyles.duration).toBeLessThanOrEqual(0.4);
  expect(panelStyles.easing).toContain("ease-out");
  expect(panelStyles.shadow).not.toBe("none");

  const blur = await page
    .getByTestId("anchor-index-backdrop")
    .evaluate((element) => getComputedStyle(element).backdropFilter);
  expect(blur).toContain("blur(10px)");

  const arrow = panel.getByTestId("anchor-external-icon");
  await expect(arrow).toHaveText("↗");
  await expect(arrow).toHaveAttribute("aria-hidden", "true");
});

test("空态展示 aria-hidden 望远镜线稿而非人物", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_indexes: [],
      used_keyword: null,
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const illustration = page.getByTestId("anchor-empty-illustration");
  await expect(illustration).toBeVisible();
  await expect(illustration).toHaveAttribute("aria-hidden", "true");
  await expect(illustration).toHaveAttribute("data-illustration", "telescope");
  expect(await illustration.evaluate((element) => element.tagName.toLowerCase())).toBe(
    "svg",
  );
  await expect(page.getByText(/人物|机器人|AI 分身|模拟答主/)).toHaveCount(0);
});

test("空索引展示新主句、话题推荐与次级直搜", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: "romantic",
      used_keyword: "冷暴力",
      anchor_keywords: ["冷暴力"],
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-index-empty")).toHaveText(EMPTY_COPY);
  await expect(page.getByTestId("anchor-index-trigger")).toHaveCount(0);
  await expect(page.getByTestId("anchor-relationship-edit")).toBeVisible();

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「亲密关系与沟通」看看");
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([[TOPIC_URL, "_blank"]]);

  const fallback = page.getByTestId("anchor-index-fallback");
  await expect(fallback).toHaveText("去知乎搜索「冷暴力」");
  await fallback.click();
  expect(await getOpenedWindows(page)).toEqual([
    [TOPIC_URL, "_blank"],
    [SEARCH_URL, "_blank"],
  ]);
});

test("空态优先使用 used_keyword 而不是 anchor_keywords", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_keywords: ["冷暴力"],
      used_keyword: "同事 抢功",
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-index-empty")).toHaveText(EMPTY_COPY);
  const fallback = page.getByTestId("anchor-index-fallback");
  await expect(fallback).toHaveText("去知乎搜索「同事 抢功」");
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
      anchor_status: "no_match",
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  await expect(page.getByTestId("anchor-index-empty")).toHaveText(EMPTY_COPY);
  await expect(page.getByTestId("anchor-topic-cta")).toBeVisible();
  await expect(page.getByTestId("anchor-index-fallback")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(0);
});

test("工作关系空态使用职场话题而不是亲密关系", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: "work",
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「职场沟通与边界」看看");
  await expect(page.getByTestId("anchor-index-empty")).not.toContainText(
    "亲密关系与沟通",
  );
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([[WORK_TOPIC_URL, "_blank"]]);
});

test("朋友关系空态使用朋友话题", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: "friend",
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「朋友关系与沟通」看看");
  await expect(topic).not.toContainText("亲密关系与沟通");
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([[FRIEND_TOPIC_URL, "_blank"]]);
});

test("债务冲突空态使用朋友金钱话题", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: "friend_debt",
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「朋友关系与金钱」看看");
  await expect(topic).not.toContainText("亲密关系与沟通");
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([
    [FRIEND_DEBT_TOPIC_URL, "_blank"],
  ]);
});

test("职场功劳冲突空态使用功劳话题", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: "work_credit",
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「职场功劳与沟通」看看");
  await expect(topic).not.toContainText("职场沟通与边界");
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([
    [WORK_CREDIT_TOPIC_URL, "_blank"],
  ]);
});

test("旧缓存缺少 anchor_topic 时回退通用话题", async ({ page }) => {
  await stubWindowOpen(page);
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "no_match",
      anchor_topic: undefined,
      anchor_keywords: [],
      used_keyword: null,
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const topic = page.getByTestId("anchor-topic-cta");
  await expect(topic).toHaveText("去「人际关系与沟通」看看");
  await expect(topic).not.toContainText("亲密关系与沟通");
  await topic.click();
  expect(await getOpenedWindows(page)).toEqual([[GENERAL_TOPIC_URL, "_blank"]]);
});

test("锚点异常展示加粗善意降级，不显示错误码或直搜", async ({ page }) => {
  await mockApi(page, {
    validate: { status: "ok" },
    analyze: {
      ...okResponse,
      anchor_status: "error",
      anchor_keywords: ["冷暴力"],
      used_keyword: "冷暴力",
      anchor_indexes: [],
    },
  });
  await page.goto("/");
  await fillAndSubmit(page);

  const degradation = page.getByTestId("anchor-index-error");
  await expect(degradation).toContainText("暂时无法连接真实世界。");
  await expect(degradation).toContainText(
    "但在向外寻找答案之前，请先看看镜子里的自己。",
  );
  await expect(degradation).toContainText(
    "因为别人的经历只是参考，而你对自己诚实的觉察，才是改变这一切的起点。",
  );
  await expect(degradation).not.toContainText(/ERR|500|错误码|请求失败/);

  const fontWeight = await degradation.evaluate(
    (element) => Number(getComputedStyle(element).fontWeight),
  );
  expect(fontWeight).toBeGreaterThanOrEqual(600);
  const color = await degradation.evaluate(
    (element) => getComputedStyle(element).color,
  );
  expect(color).not.toBe("rgb(122, 90, 68)");

  await expect(page.getByTestId("anchor-index-fallback")).toHaveCount(0);
  await expect(page.getByTestId("anchor-topic-cta")).toHaveCount(0);
  await expect(page.getByTestId("anchor-empty-illustration")).toHaveCount(0);
  await expect(
    page.getByTestId("result-view").getByRole("alert"),
  ).toHaveCount(0);
  await expect(page.getByTestId("facts-list")).toBeVisible();
  await expect(page.getByTestId("action-card")).toBeVisible();

  await expect(page.getByTestId("anchor-relationship-edit")).toBeVisible();
  await page.getByTestId("anchor-relationship-edit").click();
  await expect(page.getByTestId("relationship-picker")).toBeVisible();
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
  await expect(page.getByTestId("anchor-topic-cta")).toHaveCount(0);
  await expect(page.getByTestId("anchor-index-fallback")).toHaveCount(0);
  await expect(page.getByTestId("anchor-relationship-edit")).toHaveCount(0);
  await expect(page.getByTestId("anchor-empty-illustration")).toHaveCount(0);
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

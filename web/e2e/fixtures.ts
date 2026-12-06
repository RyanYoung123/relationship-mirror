import { expect, type Page } from "@playwright/test";
import type {
  AnchorIndex,
  AnchorRematchResponse,
  CrisisResponse,
  NeedsRelationshipResponse,
  NeedsRevisionResponse,
  OkResponse,
  StopLossResponse,
} from "../lib/types";

export const BOUNDARY_NOTICE = "这是基于有限信息的推演，不是事实。";

export const DISCLAIMER = "这是一个关系分析工具，不是情感陪伴服务。";

export const anchorIndexFixture: AnchorIndex = {
  author_name: "林间有风",
  question_title: "伴侣冷暴力怎么办",
  answer_url:
    "https://www.zhihu.com/question/000000000/answer/0000000000",
};

export const okResponse: OkResponse = {
  status: "ok",
  analysis_id: "an_test",
  facts: [
    { id: "E-001", fact: "对方 6 小时未回复" },
    { id: "E-002", fact: "此前对话正常" },
    { id: "E-003", fact: "我发了三条消息" },
  ],
  perspectives: [
    {
      id: "P-001",
      text: "对方可能只是忙于其他事情",
      evidence_ids: ["E-001", "E-002"],
      confidence: "medium",
      unsupported: false,
      scene_tags: ["已读不回"],
      boundary_notice: BOUNDARY_NOTICE,
    },
    {
      id: "P-002",
      text: "他每次都这样，从来不在乎我",
      evidence_ids: [],
      confidence: "medium",
      unsupported: true,
      scene_tags: [],
      boundary_notice: BOUNDARY_NOTICE,
    },
    {
      id: "P-003",
      text: "对方可能在用冷暴力测试你",
      evidence_ids: ["E-001"],
      confidence: "low",
      unsupported: false,
      scene_tags: ["冷暴力"],
      boundary_notice: BOUNDARY_NOTICE,
    },
  ],
  action: {
    type: "question",
    text: "你看到消息的时候，当时在忙什么？",
    evidence_ids: ["E-001"],
  },
  anchor_keywords: ["冷暴力", "不回消息"],
  used_keyword: "冷暴力",
  anchor_status: "matched",
  anchor_topic: "romantic",
  anchor_indexes: [anchorIndexFixture],
  boundary_notice: BOUNDARY_NOTICE,
};

export const needsRelationshipResponse: NeedsRelationshipResponse = {
  status: "needs_relationship",
  message: "请补充你和对方的关系，这样我才能更精准地匹配相似经历。",
};

export const needsRelationshipResult: OkResponse = {
  ...okResponse,
  anchor_keywords: [],
  used_keyword: null,
  anchor_status: "needs_relationship",
  anchor_topic: null,
  anchor_indexes: [],
};

export const rematchResponse: AnchorRematchResponse = {
  anchor_status: "matched",
  anchor_topic: "romantic",
  used_keyword: "男朋友 不回消息",
  anchor_keywords: ["男朋友 不回消息"],
  anchor_indexes: [anchorIndexFixture],
};

export const needsRevisionResponse: NeedsRevisionResponse = {
  status: "needs_revision",
  code: "inference_in_facts",
  message:
    "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）",
  flagged_terms: [
    {
      term: "故意",
      start: 1,
      end: 3,
      hint: "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）",
    },
  ],
};

export const crisisResponse: CrisisResponse = {
  status: "crisis",
  message:
    "你刚才提到的内容听起来很沉重。这个工具不能提供危机支持，请立刻联系专业援助。如果你正处于危险中，请联系身边可信任的人或拨打下方热线。",
  hotlines: [
    {
      name: "全国统一心理援助热线",
      phone: "12356",
      note: "国家卫生健康委员会设立的全国统一心理援助热线，24 小时接听",
    },
    {
      name: "北京心理危机干预中心",
      phone: "010-82951332",
      note: "24 小时心理危机干预热线",
    },
  ],
};

export const stopLossResponse: StopLossResponse = {
  status: "stop_loss",
  message:
    "我注意到，你围绕这件事分享了三次。作为一面镜子，我已经把能照出的东西都给你了。如果继续在这里分析，可能只是情绪的重复。现在，真正能改变这段关系的，是你把刚才那个问题问出口。",
  previous_action: "你看到消息的时候，当时在忙什么？",
};

interface MockOptions {
  validate?: unknown;
  analyze?: unknown;
  rematch?: unknown;
}

export async function mockApi(page: Page, options: MockOptions): Promise<void> {
  if (options.validate !== undefined) {
    await page.route("**/api/intake/validate", (route) =>
      route.fulfill({ json: options.validate }),
    );
  }
  if (options.analyze !== undefined) {
    await page.route("**/api/analyses", (route) =>
      route.fulfill({ json: options.analyze }),
    );
  }
  if (options.rematch !== undefined) {
    await page.route("**/api/anchors/rematch", (route) =>
      route.fulfill({ json: options.rematch }),
    );
  }
}

export async function fillAndSubmit(
  page: Page,
  facts = "我发了三条消息，对方 6 小时没有回复",
  thoughts = "我觉得他不在乎我",
): Promise<void> {
  await page.getByTestId("facts-field").fill(facts);
  await page.getByTestId("thoughts-field").fill(thoughts);
  await page.getByTestId("submit-button").click();
}

export async function openResult(page: Page): Promise<void> {
  await mockApi(page, { validate: { status: "ok" }, analyze: okResponse });
  await page.goto("/");
  await fillAndSubmit(page);
  await expect(page.getByTestId("result-view")).toBeVisible();
}

export async function stubWindowOpen(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const opened: Array<[string, string]> = [];
    (
      window as unknown as { __opened: Array<[string, string]> }
    ).__opened = opened;
    window.open = ((url?: string | URL | null, target?: string) => {
      opened.push([String(url ?? ""), target ?? ""]);
      return null;
    }) as typeof window.open;
  });
}

export async function getOpenedWindows(
  page: Page,
): Promise<Array<[string, string]>> {
  return page.evaluate(() => {
    const opened = (
      window as unknown as { __opened?: Array<[string, string]> }
    ).__opened;
    return opened ?? [];
  });
}

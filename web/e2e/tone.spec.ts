import { expect, test } from "@playwright/test";
import { FAREWELLS, easterEggs, pickFarewell } from "../lib/farewells";
import { inferToneType, type ToneType } from "../lib/tone";
import type { OkResponse } from "../lib/types";

const BOUNDARY = "这是基于有限信息的推演，不是事实。";

function resultWith(
  fact: string,
  options: { text?: string; sceneTags?: string[] } = {},
): OkResponse {
  return {
    status: "ok",
    analysis_id: "an_tone",
    facts: [{ id: "E-001", fact }],
    perspectives: [
      {
        id: "P-001",
        text: options.text ?? fact,
        evidence_ids: ["E-001"],
        confidence: "medium",
        unsupported: false,
        scene_tags: options.sceneTags ?? [],
        boundary_notice: BOUNDARY,
      },
    ],
    action: {
      type: "question",
      text: "你当时在忙什么？",
      evidence_ids: ["E-001"],
    },
    anchor_keywords: [],
    used_keyword: null,
    anchor_indexes: [],
    boundary_notice: BOUNDARY,
  };
}

test("职场关键词判定为 social", () => {
  expect(inferToneType(resultWith("同事抢了我的项目功劳"))).toBe("social");
  expect(inferToneType(resultWith("领导在会议上否定了我"))).toBe("social");
});

test("冷暴力与伴侣判定为 romantic", () => {
  expect(
    inferToneType(resultWith("对方说最近不想联系", { sceneTags: ["冷暴力"] })),
  ).toBe("romantic");
  expect(inferToneType(resultWith("我的伴侣一直没有回复"))).toBe("romantic");
});

test("家庭关键词判定为 family", () => {
  expect(inferToneType(resultWith("妈妈总是否定我的选择"))).toBe("family");
  expect(inferToneType(resultWith("家人又在饭桌上提起这件事"))).toBe("family");
});

test("无匹配关键词判定为 general", () => {
  expect(inferToneType(resultWith("今天下雨了，我没有带伞"))).toBe("general");
});

test("关键词同时出现时按 social → romantic → family 优先", () => {
  expect(
    inferToneType(resultWith("同事对我冷暴力", { text: "伴侣也不理解我" })),
  ).toBe("social");
  expect(
    inferToneType(resultWith("伴侣和我吵架", { text: "妈妈也站在他那边" })),
  ).toBe("romantic");
});

test("pickFarewell 的结果属于对应池与 general 池的并集", () => {
  const tones: ToneType[] = ["social", "romantic", "family", "general"];

  for (const tone of tones) {
    const pool =
      tone === "general"
        ? [...FAREWELLS.general]
        : [...FAREWELLS[tone], ...FAREWELLS.general];

    for (const random of [() => 0, () => 0.5, () => 0.999]) {
      expect(pool).toContain(pickFarewell(tone, random));
    }
  }
});

test("每个基调与贴士池都达到最低数量", () => {
  for (const tone of ["social", "romantic", "family", "general"] as const) {
    expect(FAREWELLS[tone].length).toBeGreaterThanOrEqual(4);
  }
  expect(easterEggs.length).toBeGreaterThanOrEqual(4);
});

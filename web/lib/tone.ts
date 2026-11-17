import type { OkResponse } from "./types";

export type ToneType = "social" | "romantic" | "family" | "general";

const SOCIAL_KEYWORDS = [
  "同事",
  "职场",
  "领导",
  "老板",
  "项目",
  "抢功",
  "客户",
  "合作",
] as const;

const ROMANTIC_KEYWORDS = [
  "伴侣",
  "男朋友",
  "女朋友",
  "老公",
  "老婆",
  "恋爱",
  "冷暴力",
  "已读不回",
  "暧昧",
  "分手",
] as const;

const FAMILY_KEYWORDS = [
  "父母",
  "妈妈",
  "爸爸",
  "家人",
  "亲戚",
  "家里",
] as const;

function containsAny(text: string, keywords: readonly string[]): boolean {
  return keywords.some((keyword) => text.includes(keyword));
}

/**
 * Deterministic front-end tone inference from the existing analysis result.
 * No LLM call and no backend contract change.
 */
export function inferToneType(result: OkResponse): ToneType {
  const text = [
    ...result.facts.map((fact) => fact.fact),
    ...result.perspectives.map((perspective) => perspective.text),
    ...result.perspectives.flatMap((perspective) => perspective.scene_tags),
  ].join(" ");

  if (containsAny(text, SOCIAL_KEYWORDS)) {
    return "social";
  }
  if (containsAny(text, ROMANTIC_KEYWORDS)) {
    return "romantic";
  }
  if (containsAny(text, FAMILY_KEYWORDS)) {
    return "family";
  }
  return "general";
}

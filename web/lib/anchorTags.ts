import type { AnchorTopic } from "./types";

const TAG_BY_KEYWORD: Record<string, string> = {
  冷暴力: "冷暴力 · 沟通中断",
  不回消息: "回应缺失 · 沟通中断",
  "男朋友 不回消息": "回应缺失 · 沟通中断",
  "同事 抢功": "职场 · 功劳",
  "父母 贬低": "家庭 · 贬低",
  "领导 否定": "职场 · 否定",
  "同事 排挤": "职场 · 排挤",
  长期忽视: "长期忽视 · 回应缺失",
  猜疑: "猜疑 · 安全感",
};

const FALLBACK_TAG = "关系困境 · 沟通";

export function sceneTagsForKeywords(keywords: readonly string[]): string[] {
  const tags: string[] = [];

  for (const keyword of keywords) {
    const tag = TAG_BY_KEYWORD[keyword] ?? FALLBACK_TAG;
    if (!tags.includes(tag)) {
      tags.push(tag);
    }
    if (tags.length >= 3) {
      break;
    }
  }

  return tags;
}

export function zhihuSearchUrl(keyword: string): string {
  const query = encodeURIComponent(keyword);
  return `https://www.zhihu.com/search?type=content&q=${query}`;
}

const TOPIC_LINKS: Record<AnchorTopic, { label: string; query: string }> = {
  romantic: { label: "亲密关系与沟通", query: "亲密关系 沟通" },
  family: { label: "家庭关系与沟通", query: "家庭关系 沟通" },
  work: { label: "职场沟通与边界", query: "职场沟通 边界" },
  friend: { label: "朋友关系与沟通", query: "朋友关系 沟通" },
  stranger: { label: "人际边界与沟通", query: "人际边界 沟通" },
  general: { label: "人际关系与沟通", query: "人际关系 沟通" },
  friend_debt: { label: "朋友关系与金钱", query: "朋友关系 金钱" },
  work_credit: { label: "职场功劳与沟通", query: "职场功劳 沟通" },
};

export function anchorTopicLink(topic?: AnchorTopic | null): {
  label: string;
  url: string;
} {
  const selected = topic && topic in TOPIC_LINKS ? topic : "general";
  const link = TOPIC_LINKS[selected];
  return {
    label: link.label,
    url: zhihuSearchUrl(link.query),
  };
}

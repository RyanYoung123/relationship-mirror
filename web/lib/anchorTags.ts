const TAG_BY_KEYWORD: Record<string, string> = {
  冷暴力: "冷暴力 · 沟通中断",
  不回消息: "回应缺失 · 沟通中断",
  职场冲突: "职场冲突 · 边界",
  家庭沟通: "家庭沟通 · 边界",
  长期忽视: "长期忽视 · 回应缺失",
  沟通中断: "沟通中断",
  边界: "边界 · 沟通",
  猜疑: "猜疑 · 安全感",
};

const FALLBACK_TAG = "关系困境 · 沟通";

export const DEFAULT_FALLBACK_KEYWORD = "关系沟通";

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

export function primaryKeyword(keywords: readonly string[]): string {
  return keywords.find((keyword) => keyword.trim().length > 0)?.trim()
    ?? DEFAULT_FALLBACK_KEYWORD;
}

export function zhihuSearchUrl(keyword: string): string {
  const query = encodeURIComponent(keyword);
  return `https://www.zhihu.com/search?type=content&q=${query}`;
}

export function fallbackMessage(keyword: string): string {
  return `暂时没有找到完全匹配的经历。[去知乎直接搜索‘${keyword}’]`;
}

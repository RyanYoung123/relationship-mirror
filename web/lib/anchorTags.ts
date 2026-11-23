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

export function fallbackMessage(keyword: string): string {
  return `暂时没有找到完全匹配的经历。[去知乎直接搜索‘${keyword}’]`;
}

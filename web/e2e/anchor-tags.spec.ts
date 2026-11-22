import { expect, test } from "@playwright/test";
import {
  DEFAULT_FALLBACK_KEYWORD,
  fallbackMessage,
  primaryKeyword,
  sceneTagsForKeywords,
  zhihuSearchUrl,
} from "../lib/anchorTags";

test("按关键词生成展示标签并去重", () => {
  expect(sceneTagsForKeywords(["冷暴力", "不回消息"])).toEqual([
    "冷暴力 · 沟通中断",
    "回应缺失 · 沟通中断",
  ]);
  expect(sceneTagsForKeywords(["冷暴力", "冷暴力"])).toEqual([
    "冷暴力 · 沟通中断",
  ]);
});

test("标签最多三个", () => {
  expect(
    sceneTagsForKeywords([
      "冷暴力",
      "不回消息",
      "职场冲突",
      "家庭沟通",
      "长期忽视",
    ]),
  ).toHaveLength(3);
});

test("未知关键词回退为通用标签", () => {
  expect(sceneTagsForKeywords(["没有映射的词"])).toEqual([
    "关系困境 · 沟通",
  ]);
});

test("主关键词为空时使用安全默认值", () => {
  expect(primaryKeyword([])).toBe(DEFAULT_FALLBACK_KEYWORD);
  expect(primaryKeyword(["", "冷暴力"])).toBe("冷暴力");
});

test("兜底文案严格使用第一个关键词", () => {
  expect(fallbackMessage("冷暴力")).toBe(
    "暂时没有找到完全匹配的经历。[去知乎直接搜索‘冷暴力’]",
  );
});

test("知乎搜索链接对关键词编码", () => {
  expect(zhihuSearchUrl("冷 暴力")).toBe(
    "https://www.zhihu.com/search?type=content&q=%E5%86%B7%20%E6%9A%B4%E5%8A%9B",
  );
});

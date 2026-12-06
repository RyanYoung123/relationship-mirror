import { expect, test } from "@playwright/test";
import {
  anchorTopicLink,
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

test("具体场景词使用对应标签", () => {
  expect(sceneTagsForKeywords(["同事 抢功"])).toEqual(["职场 · 功劳"]);
  expect(sceneTagsForKeywords(["父母 贬低"])).toEqual(["家庭 · 贬低"]);
  expect(sceneTagsForKeywords(["男朋友 不回消息"])).toEqual([
    "回应缺失 · 沟通中断",
  ]);
});

test("知乎搜索链接对关键词编码", () => {
  expect(zhihuSearchUrl("冷 暴力")).toBe(
    "https://www.zhihu.com/search?type=content&q=%E5%86%B7%20%E6%9A%B4%E5%8A%9B",
  );
});

test("每种 anchor_topic 都有对应标签与搜索 URL", () => {
  expect(anchorTopicLink("romantic")).toEqual({
    label: "亲密关系与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E4%BA%B2%E5%AF%86%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink("family")).toEqual({
    label: "家庭关系与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E5%AE%B6%E5%BA%AD%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink("work")).toEqual({
    label: "职场沟通与边界",
    url: "https://www.zhihu.com/search?type=content&q=%E8%81%8C%E5%9C%BA%E6%B2%9F%E9%80%9A%20%E8%BE%B9%E7%95%8C",
  });
  expect(anchorTopicLink("friend")).toEqual({
    label: "朋友关系与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E6%9C%8B%E5%8F%8B%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink("stranger")).toEqual({
    label: "人际边界与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E4%BA%BA%E9%99%85%E8%BE%B9%E7%95%8C%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink("general")).toEqual({
    label: "人际关系与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E4%BA%BA%E9%99%85%E5%85%B3%E7%B3%BB%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink("friend_debt")).toEqual({
    label: "朋友关系与金钱",
    url: "https://www.zhihu.com/search?type=content&q=%E6%9C%8B%E5%8F%8B%E5%85%B3%E7%B3%BB%20%E9%87%91%E9%92%B1",
  });
  expect(anchorTopicLink("work_credit")).toEqual({
    label: "职场功劳与沟通",
    url: "https://www.zhihu.com/search?type=content&q=%E8%81%8C%E5%9C%BA%E5%8A%9F%E5%8A%B3%20%E6%B2%9F%E9%80%9A",
  });
  expect(anchorTopicLink(null)).toEqual(anchorTopicLink("general"));
  expect(anchorTopicLink(undefined)).toEqual(anchorTopicLink("general"));
});

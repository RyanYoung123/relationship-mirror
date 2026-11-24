"""Extract concrete subject + behavior keywords for Zhihu CLI search.

Only whitelisted subjects, concrete behavior terms, and concrete scene tags are
inspected. Abstract words such as ``边界`` or ``沟通`` never leave this module,
and the original narrative is never returned verbatim.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from mirror_api.schemas import Fact, Perspective

__all__ = ["ABSTRACT_KEYWORDS", "MAX_KEYWORDS", "extract_keywords"]

MAX_KEYWORDS = 3

ABSTRACT_KEYWORDS = frozenset(
    {
        "边界",
        "沟通",
        "内耗",
        "情绪",
        "关系",
        "自我",
        "成长",
        "安全感",
        "信任",
        "亲密关系",
        "冲突",
        "压力",
        "焦虑",
        "依赖",
        "回避",
        "讨好",
        "职场冲突",
        "家庭沟通",
    }
)

# Longer terms first within a family so "男朋友" wins over "朋友".
_SUBJECTS: tuple[str, ...] = (
    "男朋友",
    "女朋友",
    "老公",
    "老婆",
    "伴侣",
    "对象",
    "同事",
    "领导",
    "老板",
    "上司",
    "父母",
    "妈妈",
    "爸爸",
    "爸妈",
    "家人",
    "朋友",
    "闺蜜",
    "兄弟",
)


@dataclass(frozen=True, slots=True)
class _Behavior:
    keyword: str
    terms: tuple[str, ...]


# Order is intentional: "贬低" wins over "否定" when both appear.
_BEHAVIORS: tuple[_Behavior, ...] = (
    _Behavior(
        "抢功",
        ("抢功", "抢了功劳", "抢了我的功劳", "抢了我的项目功劳", "抢走功劳", "抢了", "抢走", "冒领"),
    ),
    _Behavior("贬低", ("贬低", "贬损", "羞辱", "打击", "看不起")),
    _Behavior("否定", ("否定", "不认可")),
    _Behavior("控制", ("控制", "干涉", "管太多", "不允许")),
    _Behavior(
        "不回消息",
        (
            "不回消息",
            "不回微信",
            "不回信息",
            "不回复",
            "没有回复",
            "没回消息",
            "没回复",
            "未回复",
            "没回",
            "微信不回",
            "已读不回",
        ),
    ),
    _Behavior("不接电话", ("电话不接", "不接电话")),
    _Behavior("敷衍", ("敷衍",)),
    _Behavior("不主动", ("不主动",)),
    _Behavior("回避", ("回避",)),
    _Behavior("冷暴力", ("冷暴力", "冷处理")),
    _Behavior("冷战", ("冷战", "沉默", "不说话", "不理人", "没理我")),
    _Behavior("长期忽视", ("长期忽视", "忽视", "无视", "当空气", "忽略")),
    _Behavior("排挤", ("排挤", "孤立", "边缘化")),
    _Behavior("猜疑", ("猜疑", "怀疑", "查手机", "翻手机")),
    _Behavior("出轨", ("出轨", "背叛", "外遇")),
    _Behavior("撒谎", ("撒谎", "说谎", "骗我")),
    _Behavior("比较", ("比较", "别人家的孩子", "攀比")),
    _Behavior("打断", ("打断", "插话")),
    _Behavior("吵架", ("吵架", "争吵")),
)

_SCENE_KEYWORDS: dict[str, str] = {
    "冷暴力": "冷暴力",
    "已读不回": "不回消息",
    "长期忽视": "长期忽视",
    "争吵后沉默": "冷战",
    "反复猜疑": "猜疑",
}


def _find_subject(text: str) -> str | None:
    matches = [
        (text.find(subject), -len(subject), subject)
        for subject in _SUBJECTS
        if subject in text
    ]
    if not matches:
        return None
    return min(matches)[2]


def _find_behavior(text: str) -> str | None:
    for behavior in _BEHAVIORS:
        if any(term in text for term in behavior.terms):
            return behavior.keyword
    return None


def _keyword_for_fact(text: str, relationship_subject: str | None) -> str | None:
    behavior = _find_behavior(text)
    if behavior is None:
        return None

    subject = relationship_subject or _find_subject(text)
    keyword = f"{subject} {behavior}" if subject else behavior
    return None if keyword in ABSTRACT_KEYWORDS else keyword


def extract_keywords(
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
    *,
    relationship_subject: str | None = None,
) -> list[str]:
    """Return up to three concrete, deduplicated keywords in first-seen order."""
    keywords: list[str] = []

    for item in facts:
        keyword = _keyword_for_fact(item.fact, relationship_subject)
        if keyword and keyword not in keywords:
            keywords.append(keyword)
            if len(keywords) >= MAX_KEYWORDS:
                return keywords

    for perspective in perspectives:
        for tag in perspective.scene_tags:
            keyword = _SCENE_KEYWORDS.get(tag)
            if relationship_subject:
                keyword = f"{relationship_subject} {keyword}" if keyword else None
            if keyword and keyword not in keywords:
                keywords.append(keyword)
                if len(keywords) >= MAX_KEYWORDS:
                    return keywords

    return keywords

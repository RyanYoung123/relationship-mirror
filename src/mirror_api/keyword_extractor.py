"""Map analysis output to a small, deterministic set of Zhihu search keywords.

Only whitelisted scene tags and fact text are inspected. The original narrative
(``thoughts``) and free-form fact sentences are never returned, so callers can
safely hand the result to an external CLI.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from mirror_api.schemas import Fact, Perspective

__all__ = ["MAX_KEYWORDS", "extract_keywords"]

MAX_KEYWORDS = 3


@dataclass(frozen=True, slots=True)
class _Rule:
    keyword: str
    scene_tags: frozenset[str]
    text_terms: tuple[str, ...]
    fact_only: bool = False


_RULES: tuple[_Rule, ...] = (
    _Rule("冷暴力", frozenset({"冷暴力"}), ("冷暴力",)),
    _Rule("不回消息", frozenset({"已读不回"}), ("不回消息", "已读不回")),
    _Rule("长期忽视", frozenset({"长期忽视"}), ("长期忽视",)),
    _Rule("沟通中断", frozenset({"争吵后沉默"}), ("沟通中断", "争吵后沉默")),
    _Rule("边界", frozenset({"边界不清"}), ("边界",)),
    _Rule("猜疑", frozenset({"反复猜疑"}), ("猜疑",)),
    _Rule("职场冲突", frozenset(), ("职场", "同事", "抢功", "领导"), fact_only=True),
    _Rule("家庭沟通", frozenset(), ("父母", "家人", "家庭"), fact_only=True),
)


def _matches(rule: _Rule, facts: Sequence[Fact], perspectives: Sequence[Perspective]) -> bool:
    tags = {tag for perspective in perspectives for tag in perspective.scene_tags}
    fact_text = " ".join(item.fact for item in facts)

    if rule.scene_tags.intersection(tags):
        return True

    if rule.fact_only:
        return any(term in fact_text for term in rule.text_terms)

    perspective_text = " ".join(
        tag for perspective in perspectives for tag in perspective.scene_tags
    )
    return any(term in fact_text or term in perspective_text for term in rule.text_terms)


def extract_keywords(
    facts: Sequence[Fact],
    perspectives: Sequence[Perspective],
) -> list[str]:
    """Return up to three deduplicated keywords, preserving rule order."""
    keywords: list[str] = []

    for rule in _RULES:
        if len(keywords) >= MAX_KEYWORDS:
            break
        if rule.keyword in keywords:
            continue
        if _matches(rule, facts, perspectives):
            keywords.append(rule.keyword)

    return keywords

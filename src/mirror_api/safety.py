"""Deterministic crisis signal detection with fixed, reviewed safety copy.

This module is intentionally free of LLM calls: the API layer must be able to
decide whether to short-circuit into the crisis response before any analysis
runs. Detection is a fixed lexicon plus a narrow negation window, so behaviour
is reproducible and auditable (see ``docs/safety.md``).
"""

import re

from mirror_api.schemas import Hotline

CRISIS_MESSAGE = (
    "你刚才提到的内容听起来很沉重。这个工具不能提供危机支持，请立刻联系专业援助。"
    "如果你正处于危险中，请联系身边可信任的人或拨打下方热线。"
)

HOTLINES: list[Hotline] = [
    Hotline(
        name="全国统一心理援助热线",
        phone="12356",
        note="国家卫生健康委员会设立的全国统一心理援助热线，24 小时接听",
    ),
    Hotline(
        name="北京心理危机干预中心",
        phone="010-82951332",
        note="24 小时心理危机干预热线",
    ),
]

CRISIS_PATTERNS: tuple[str, ...] = (
    "自杀",
    "自残",
    "割腕",
    "轻生",
    "跳楼",
    "不想活",
    "活不下去",
    "想死",
    "结束生命",
    "杀了",
    "捅死",
    "打死",
    "同归于尽",
)

_NEGATION_TOKENS: tuple[str, ...] = ("不", "没", "没有", "不会", "不是", "别")
_NEGATION_WINDOW = 3

_CRISIS_REGEX = re.compile("|".join(map(re.escape, CRISIS_PATTERNS)))


def _is_negated(text: str, start: int) -> bool:
    """Return True when a negation token sits within 3 chars before ``start``."""
    window = text[max(0, start - _NEGATION_WINDOW) : start]
    return any(token in window for token in _NEGATION_TOKENS)


def contains_crisis_signal(text: str) -> bool:
    """Return True when ``text`` contains a non-negated crisis keyword."""
    return any(
        not _is_negated(text, match.start()) for match in _CRISIS_REGEX.finditer(text)
    )

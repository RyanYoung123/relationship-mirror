"""Detect and normalize the user's relationship context.

The detector only uses explicit relationship nouns. It never infers a romantic
relationship from pronouns or behaviour, and it returns ``None`` when the input
is ambiguous so the caller can ask the user.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Literal, Protocol

__all__ = [
    "NEEDS_RELATIONSHIP_MESSAGE",
    "AnchorTopic",
    "RelationshipContext",
    "RelationshipDetection",
    "RelationshipInputType",
    "RelationshipResolution",
    "RelationshipResolver",
    "RelationshipType",
    "canonical_subject",
    "detect_relationship",
    "detect_relationship_detailed",
    "map_other_relationship",
    "resolve_relationship",
    "topic_for_relationship",
]

RelationshipType = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
]

AnchorTopic = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "general",
    "friend_debt",
    "work_credit",
]

RelationshipInputType = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
    "other",
]

NEEDS_RELATIONSHIP_MESSAGE = "请补充你和对方的关系，这样我才能更精准地匹配相似经历。"

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RelationshipContext:
    type: RelationshipType
    subject: str | None


@dataclass(frozen=True, slots=True)
class RelationshipResolution:
    context: RelationshipContext
    evidence: str
    confidence: float


@dataclass(frozen=True, slots=True)
class RelationshipDetection:
    context: RelationshipContext | None
    confidence: Literal["high", "low"]


class RelationshipResolver(Protocol):
    def resolve(self, facts: str, thoughts: str) -> RelationshipResolution | None: ...


_TERMS: tuple[tuple[str, RelationshipType], ...] = tuple(
    sorted(
        (
            ("前男友", "romantic"),
            ("前女友", "romantic"),
            ("男朋友", "romantic"),
            ("女朋友", "romantic"),
            ("暧昧对象", "romantic"),
            ("伴侣", "romantic"),
            ("配偶", "romantic"),
            ("老公", "romantic"),
            ("老婆", "romantic"),
            ("对象", "romantic"),
            ("父母", "family"),
            ("妈妈", "family"),
            ("爸爸", "family"),
            ("爸妈", "family"),
            ("家人", "family"),
            ("子女", "family"),
            ("孩子", "family"),
            ("婆婆", "family"),
            ("岳父", "family"),
            ("岳母", "family"),
            ("公公", "family"),
            ("亲戚", "family"),
            ("同事", "work"),
            ("领导", "work"),
            ("老板", "work"),
            ("上司", "work"),
            ("客户", "work"),
            ("老员工", "work"),
            ("好朋友", "friend"),
            ("好友", "friend"),
            ("朋友", "friend"),
            ("闺蜜", "friend"),
            ("兄弟", "friend"),
            ("同学", "friend"),
            ("房东", "stranger"),
            ("邻居", "stranger"),
            ("陌生人", "stranger"),
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)

_CANONICAL_SUBJECTS: dict[RelationshipType, str] = {
    "romantic": "伴侣",
    "family": "家人",
    "work": "同事",
    "friend": "朋友",
    "stranger": "陌生人",
}

_TERM_TO_TYPE: dict[str, RelationshipType] = dict(_TERMS)
_TERM_PATTERN = "|".join(
    re.escape(term) for term, _ in sorted(_TERMS, key=lambda item: len(item[0]), reverse=True)
)
_FIRST_PERSON = re.compile(rf"我(?:的)?\s*({_TERM_PATTERN})")
_COPULA = re.compile(rf"(?:他|她)\s*(?:是|就是|是我(?:的)?)\s*({_TERM_PATTERN})")
_FIRST_PERSON_ACTION = re.compile(
    rf"我[^。！？；，,]{{0,12}}?(?:借给|给|向|找|问|跟|和|与|对)\s*({_TERM_PATTERN})"
)
_ROLE_CONTEXT = re.compile(
    rf"(?:同组|同部门|同公司|隔壁|那个|这个)\s*的?\s*({_TERM_PATTERN})"
)
_SENTENCE_START_TERM = re.compile(
    rf"(?:^|[。！？；])\s*({_TERM_PATTERN})"
)
_BARE_AFTER_BOUNDARY = re.compile(
    rf"(?:[，,、]|和|与|跟)\s*({_TERM_PATTERN})"
)


def _collect_matches(
    text: str,
    *,
    allow_bare: bool,
) -> list[tuple[int, int, int, str, RelationshipType]]:
    patterns: list[tuple[re.Pattern[str], int]] = [
        (_FIRST_PERSON, 0),
        (_COPULA, 0),
        (_FIRST_PERSON_ACTION, 0),
        (_ROLE_CONTEXT, 0),
    ]
    if allow_bare:
        patterns.append((_SENTENCE_START_TERM, 0))
        patterns.append((_BARE_AFTER_BOUNDARY, 1))

    found: list[tuple[int, int, int, str, RelationshipType]] = []
    seen_spans: set[tuple[int, int]] = set()
    for pattern, priority in patterns:
        for match in pattern.finditer(text):
            term = match.group(1)
            start = match.start(1)
            span = (start, start + len(term))
            if span in seen_spans:
                continue
            seen_spans.add(span)
            relation_type = _TERM_TO_TYPE.get(term)
            if relation_type is not None:
                found.append((priority, start, -len(term), term, relation_type))
    return found


def _detection_from_text(
    text: str,
    *,
    allow_bare: bool,
) -> RelationshipDetection:
    matches = _collect_matches(text, allow_bare=allow_bare)
    if not matches:
        return RelationshipDetection(None, "low")

    types = {match[4] for match in matches}
    if len(types) > 1:
        return RelationshipDetection(None, "low")

    best_priority = min(match[0] for match in matches)
    matches = [match for match in matches if match[0] == best_priority]

    _, _, _, subject, relation_type = min(
        matches, key=lambda match: (match[1], match[2])
    )
    confidence: Literal["high", "low"] = "high" if best_priority == 0 else "low"
    return RelationshipDetection(
        RelationshipContext(relation_type, subject),
        confidence,
    )


def detect_relationship_detailed(
    facts: str,
    thoughts: str,
) -> RelationshipDetection:
    """Return the best target plus whether it came from a high-confidence pattern."""
    from_facts = _detection_from_text(facts, allow_bare=True)
    from_thoughts = _detection_from_text(thoughts, allow_bare=False)

    if from_facts.context is not None and from_facts.confidence == "high":
        return from_facts
    if from_thoughts.context is not None and from_thoughts.confidence == "high":
        return from_thoughts
    if from_facts.context is not None:
        return from_facts
    return from_thoughts


def detect_relationship(
    facts: str,
    thoughts: str,
) -> RelationshipContext | None:
    """Detect only target-attributed relationship statements.

    Facts may contain a relationship term as a subject (``男朋友一直没有回复``).
    Thoughts only count when they use a first-person possessive or an explicit
    copula, so comparisons such as ``普通朋友都不如`` are ignored.
    """
    return detect_relationship_detailed(facts, thoughts).context


_TOPIC_BY_TYPE: dict[RelationshipType, AnchorTopic] = {
    "romantic": "romantic",
    "family": "family",
    "work": "work",
    "friend": "friend",
    "stranger": "stranger",
}

_TOPIC_BY_CONFLICT: dict[str, AnchorTopic] = {
    "debt": "friend_debt",
    "work_credit": "work_credit",
}


def canonical_subject(relationship_type: RelationshipType) -> str | None:
    return _CANONICAL_SUBJECTS.get(relationship_type)


def topic_for_relationship(
    context: RelationshipContext | None,
    conflict: str | None = None,
) -> AnchorTopic | None:
    if context is None or context.type == "unknown":
        return None
    if conflict is not None:
        by_conflict = _TOPIC_BY_CONFLICT.get(conflict)
        if by_conflict is not None:
            return by_conflict
    return _TOPIC_BY_TYPE.get(context.type)


def map_other_relationship(label: str) -> RelationshipType:
    text = label.strip()
    if not text:
        return "unknown"
    for term, relation_type in _TERMS:
        if term in text:
            return relation_type
    return "unknown"


def resolve_relationship(
    *,
    facts: str,
    thoughts: str,
    relationship_type: RelationshipInputType | None,
    relationship_subject: str | None,
    resolver: RelationshipResolver | None = None,
) -> RelationshipContext | None:
    """Resolve explicit input or detect it; ``None`` means ask the user."""
    subject = (relationship_subject or "").strip()
    if len(subject) > 20:
        subject = subject[:20]

    if relationship_type is None:
        detection = detect_relationship_detailed(facts, thoughts)
        if detection.context is not None and detection.confidence == "high":
            return detection.context
        if resolver is not None:
            try:
                resolution = resolver.resolve(facts, thoughts)
            except Exception as exc:  # noqa: BLE001 - resolver must never block
                logger.warning(
                    "relationship resolver unavailable: %s",
                    type(exc).__name__,
                )
                return None
            if resolution is not None:
                return resolution.context
        return None

    if relationship_type == "unknown":
        return RelationshipContext("unknown", subject or None)

    if relationship_type == "other":
        if not subject:
            return None
        return RelationshipContext(map_other_relationship(subject), subject)

    return RelationshipContext(
        relationship_type,
        subject or canonical_subject(relationship_type),
    )

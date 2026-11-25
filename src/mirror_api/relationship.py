"""Detect and normalize the user's relationship context.

The detector only uses explicit relationship nouns. It never infers a romantic
relationship from pronouns or behaviour, and it returns ``None`` when the input
is ambiguous so the caller can ask the user.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

__all__ = [
    "NEEDS_RELATIONSHIP_MESSAGE",
    "RelationshipContext",
    "RelationshipInputType",
    "RelationshipType",
    "canonical_subject",
    "detect_relationship",
    "map_other_relationship",
    "resolve_relationship",
]

RelationshipType = Literal[
    "romantic",
    "family",
    "work",
    "friend",
    "stranger",
    "unknown",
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


@dataclass(frozen=True, slots=True)
class RelationshipContext:
    type: RelationshipType
    subject: str | None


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
_BARE_AFTER_BOUNDARY = re.compile(
    rf"(?:^|[。！？；，,、]|和|与|跟)\s*({_TERM_PATTERN})"
)


def _collect_matches(
    text: str,
    *,
    allow_bare: bool,
) -> list[tuple[int, int, str, RelationshipType]]:
    patterns = [_FIRST_PERSON, _COPULA]
    if allow_bare:
        patterns.append(_BARE_AFTER_BOUNDARY)

    found: list[tuple[int, int, str, RelationshipType]] = []
    seen_spans: set[tuple[int, int]] = set()
    for pattern in patterns:
        for match in pattern.finditer(text):
            term = match.group(1)
            start = match.start(1)
            span = (start, start + len(term))
            if span in seen_spans:
                continue
            seen_spans.add(span)
            relation_type = _TERM_TO_TYPE.get(term)
            if relation_type is not None:
                found.append((start, -len(term), term, relation_type))
    return found


def _context_from_text(
    text: str,
    *,
    allow_bare: bool,
) -> RelationshipContext | None:
    matches = _collect_matches(text, allow_bare=allow_bare)
    if not matches:
        return None

    types = {match[3] for match in matches}
    if len(types) > 1:
        return None

    _, _, subject, relation_type = min(matches)
    return RelationshipContext(relation_type, subject)


def detect_relationship(
    facts: str,
    thoughts: str,
) -> RelationshipContext | None:
    """Detect only high-confidence, target-attributed relationship statements.

    Facts may contain a relationship term as a subject (``男朋友一直没有回复``).
    Thoughts only count when they use a first-person possessive or an explicit
    copula, so comparisons such as ``普通朋友都不如`` are ignored.
    """
    from_facts = _context_from_text(facts, allow_bare=True)
    if from_facts is not None:
        return from_facts
    return _context_from_text(thoughts, allow_bare=False)


def canonical_subject(relationship_type: RelationshipType) -> str | None:
    return _CANONICAL_SUBJECTS.get(relationship_type)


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
) -> RelationshipContext | None:
    """Resolve explicit input or detect it; ``None`` means ask the user."""
    subject = (relationship_subject or "").strip()
    if len(subject) > 20:
        subject = subject[:20]

    if relationship_type is None:
        return detect_relationship(facts, thoughts)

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

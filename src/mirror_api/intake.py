"""Intake validation: reject empty facts and flag inference language.

Facts must describe observable behaviour or quoted language. Words that encode
an interpretation of the other person's intent or attitude are flagged so the
caller can ask for a rewrite instead of analysing an inference as fact.
"""

import re
from dataclasses import dataclass
from typing import Literal

from mirror_api.lexicon import EMPTY_FACTS_MESSAGE, INFERENCE_TERMS
from mirror_api.schemas import FlaggedTerm

__all__ = [
    "EMPTY_FACTS_MESSAGE",
    "INFERENCE_TERMS",
    "IntakeDecision",
    "build_inference_hint",
    "find_inference_terms",
    "validate_intake",
]

IntakeKind = Literal["ok", "empty_facts", "needs_revision"]

# Longer alternatives first so a term such as "不在乎" wins over "在乎" when
# both could start at the same offset.
_INFERENCE_REGEX = re.compile(
    "|".join(map(re.escape, sorted(INFERENCE_TERMS, key=len, reverse=True)))
)
_WORD_REGEX = re.compile(r"\w")


@dataclass(frozen=True)
class IntakeDecision:
    kind: IntakeKind
    message: str = ""
    flagged_terms: tuple[FlaggedTerm, ...] = ()


def build_inference_hint(term: str) -> str:
    """Return the fixed rewrite hint shown for one flagged inference term."""
    return f"‘{term}’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）"


def find_inference_terms(text: str) -> list[FlaggedTerm]:
    """Return lexicon hits in order of appearance, with exact offsets."""
    return [
        FlaggedTerm(
            term=match.group(),
            start=match.start(),
            end=match.end(),
            hint=build_inference_hint(match.group()),
        )
        for match in _INFERENCE_REGEX.finditer(text)
    ]


def validate_intake(facts_text: str, thoughts_text: str) -> IntakeDecision:
    """Classify intake text as ``empty_facts``, ``needs_revision`` or ``ok``.

    ``thoughts_text`` is intentionally never scanned: inferred language is
    expected there and is handled by a later stage.
    """
    del thoughts_text

    if not facts_text.strip() or _WORD_REGEX.search(facts_text) is None:
        return IntakeDecision(kind="empty_facts", message=EMPTY_FACTS_MESSAGE)

    flagged = tuple(find_inference_terms(facts_text))
    if flagged:
        return IntakeDecision(
            kind="needs_revision",
            message=flagged[0].hint,
            flagged_terms=flagged,
        )

    return IntakeDecision(kind="ok")

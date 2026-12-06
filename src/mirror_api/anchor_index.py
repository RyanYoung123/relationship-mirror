"""Turn raw Zhihu CLI output into the three-field public index.

Sanitization is deliberately strict: unknown fields are dropped, long text is
discarded, and only http(s) links on ``zhihu.com`` survive. The service absorbs
every CLI failure so an anchor lookup can never block the analysis response.
"""

from __future__ import annotations

import html
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

from mirror_api.conflict_domain import (
    ConflictDomain,
    ConflictDomainResolver,
    conflict_from_keywords,
    query_for_conflict,
)
from mirror_api.keyword_extractor import extract_keywords
from mirror_api.relationship import RelationshipContext, RelationshipType
from mirror_api.schemas import AnchorIndex, Fact, Perspective

AnchorStatus = Literal["matched", "no_match", "needs_relationship", "error"]

__all__ = [
    "MAX_INDEXES",
    "AnchorCandidate",
    "AnchorIndexResult",
    "AnchorIndexService",
    "parse_candidates",
    "sanitize_results",
]

MAX_INDEXES = 5
MAX_AUTHOR_CHARS = 64
MAX_TITLE_CHARS = 200
MAX_CONTENT_CHARS = 500

_ENVELOPE_KEYS = ("items", "data", "results", "answers")
_AUTHOR_KEYS = ("AuthorName", "author_name", "Author.Name", "author.name", "author")
_TITLE_KEYS = ("question_title", "Title", "title", "question.title")
_URL_KEYS = ("answer_url", "Url", "url", "link")
_CONTENT_TYPE_KEYS = ("ContentType", "content_type")
_CONTENT_TEXT_KEYS = ("ContentText", "content_text", "Summary", "summary")
_HTML_TAG = re.compile(r"<[^>]*>")
_WHITESPACE = re.compile(r"\s+")

logger = logging.getLogger(__name__)


class SearchClient(Protocol):
    def search(self, keyword: str, count: int | None = None) -> Any: ...


class Quota(Protocol):
    def try_acquire(self) -> bool: ...


class CandidateReranker(Protocol):
    def rerank(
        self,
        facts: Sequence[Fact],
        candidates: Sequence[AnchorCandidate],
        *,
        relationship_type: RelationshipType | None = None,
        relationship_subject: str | None = None,
        conflict: ConflictDomain | None = None,
    ) -> list[AnchorCandidate]: ...


def _lookup(mapping: Any, path: str) -> Any:
    """Case-insensitive dotted lookup that tolerates non-dict nodes."""
    current = mapping
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        found = next(
            (
                value
                for key, value in current.items()
                if isinstance(key, str) and key.lower() == part.lower()
            ),
            None,
        )
        if found is None:
            return None
        current = found
    return current


def _extract_items(raw: Any) -> list[Any]:
    if isinstance(raw, list):
        return raw

    if isinstance(raw, dict):
        for key in _ENVELOPE_KEYS:
            value = _lookup(raw, key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                for nested in _ENVELOPE_KEYS:
                    nested_value = _lookup(value, nested)
                    if isinstance(nested_value, list):
                        return nested_value

    return []


def _as_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, dict):
        nested = _lookup(value, "name")
        if isinstance(nested, str):
            return nested
    return ""


def _clean(value: Any, *, limit: int) -> str:
    text = _as_text(value)
    if not text:
        return ""
    text = _HTML_TAG.sub("", text)
    text = html.unescape(text)
    text = _WHITESPACE.sub(" ", text).strip()
    return text[:limit]


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None

    candidate = value.strip()
    if not candidate:
        return None

    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https"):
        return None

    host = (parsed.hostname or "").lower()
    if host != "zhihu.com" and not host.endswith(".zhihu.com"):
        return None

    return candidate


def _first(raw: dict[Any, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        value = _lookup(raw, key)
        if value is not None:
            return value
    return None


def _is_answer(entry: dict[Any, Any]) -> bool:
    content_type = _first(entry, _CONTENT_TYPE_KEYS)
    return isinstance(content_type, str) and content_type.strip().lower() == "answer"


@dataclass(frozen=True, slots=True)
class AnchorCandidate:
    id: int
    author_name: str
    question_title: str
    content_text: str
    answer_url: str
    content_type: str


def parse_candidates(raw: Any, *, limit: int = MAX_INDEXES) -> list[AnchorCandidate]:
    """Parse Answer candidates, retaining short text only for internal rerank."""
    max_items = min(max(limit, 0), MAX_INDEXES)
    if max_items == 0:
        return []

    candidates: list[AnchorCandidate] = []
    seen_urls: set[str] = set()

    for entry in _extract_items(raw):
        if not isinstance(entry, dict) or not _is_answer(entry):
            continue

        author_name = _clean(_first(entry, _AUTHOR_KEYS), limit=MAX_AUTHOR_CHARS)
        question_title = _clean(_first(entry, _TITLE_KEYS), limit=MAX_TITLE_CHARS)
        content_text = _clean(_first(entry, _CONTENT_TEXT_KEYS), limit=MAX_CONTENT_CHARS)
        answer_url = _safe_url(_first(entry, _URL_KEYS))

        if not author_name or not question_title or not answer_url:
            continue
        if answer_url in seen_urls:
            continue

        seen_urls.add(answer_url)
        candidates.append(
            AnchorCandidate(
                id=len(candidates),
                author_name=author_name,
                question_title=question_title,
                content_text=content_text,
                answer_url=answer_url,
                content_type=_as_text(_first(entry, _CONTENT_TYPE_KEYS)) or "Answer",
            )
        )

        if len(candidates) >= max_items:
            break

    return candidates


def sanitize_results(raw: Any, *, limit: int = MAX_INDEXES) -> list[AnchorIndex]:
    """Return at most five unique indexes with only the public three fields."""
    return [
        AnchorIndex(
            author_name=candidate.author_name,
            question_title=candidate.question_title,
            answer_url=candidate.answer_url,
        )
        for candidate in parse_candidates(raw, limit=limit)
    ]


@dataclass(frozen=True, slots=True)
class AnchorIndexResult:
    keywords: list[str]
    used_keyword: str | None
    indexes: list[AnchorIndex]
    status: AnchorStatus = "no_match"
    conflict: ConflictDomain | None = None


class AnchorIndexService:
    """Keyword extraction + one CLI call + sanitization, with silent fallback."""

    def __init__(
        self,
        *,
        cli: SearchClient,
        quota: Quota,
        count: int = MAX_INDEXES,
        limit: int = MAX_INDEXES,
        reranker: CandidateReranker | None = None,
        domain_resolver: ConflictDomainResolver | None = None,
    ) -> None:
        self._cli = cli
        self._quota = quota
        self._count = count
        self._limit = limit
        self._reranker = reranker
        self._domain_resolver = domain_resolver

    def build(
        self,
        facts: Sequence[Fact],
        perspectives: Sequence[Perspective],
        *,
        relationship: RelationshipContext | None = None,
    ) -> AnchorIndexResult:
        if relationship is None or relationship.type == "unknown":
            return AnchorIndexResult(
                keywords=[],
                used_keyword=None,
                indexes=[],
                status="needs_relationship",
            )

        keywords = extract_keywords(
            facts,
            perspectives,
            relationship_subject=relationship.subject,
        )
        conflict = conflict_from_keywords(keywords)

        if not keywords and self._domain_resolver is not None:
            try:
                resolution = self._domain_resolver.resolve(facts, perspectives)
            except Exception as exc:  # noqa: BLE001 - fallback must never block
                logger.warning(
                    "conflict domain resolver unavailable: %s",
                    type(exc).__name__,
                )
                resolution = None
            if resolution is not None:
                query = query_for_conflict(resolution.domain, relationship.subject)
                if query:
                    keywords = [query]
                    conflict = resolution.domain

        if not keywords:
            return AnchorIndexResult(
                keywords=[],
                used_keyword=None,
                indexes=[],
                status="no_match",
                conflict=None,
            )

        if not self._quota.try_acquire():
            return AnchorIndexResult(
                keywords=keywords,
                used_keyword=None,
                indexes=[],
                status="no_match",
                conflict=conflict,
            )

        used_keyword = keywords[0]
        try:
            raw = self._cli.search(used_keyword, count=self._count)
            candidates = parse_candidates(raw, limit=self._limit)
        except Exception as exc:  # noqa: BLE001 - anchors must never block analysis
            logger.warning(
                "zhihu cli anchor search unavailable: %s",
                type(exc).__name__,
            )
            return AnchorIndexResult(
                keywords=keywords,
                used_keyword=used_keyword,
                indexes=[],
                status="error",
                conflict=conflict,
            )

        if self._reranker is not None and candidates:
            try:
                candidates = self._reranker.rerank(
                    facts,
                    candidates,
                    relationship_type=relationship.type,
                    relationship_subject=relationship.subject,
                    conflict=conflict,
                )
            except Exception as exc:  # noqa: BLE001 - rerank must never block analysis
                logger.warning(
                    "anchor rerank unavailable: %s",
                    type(exc).__name__,
                )
                return AnchorIndexResult(
                    keywords=keywords,
                    used_keyword=used_keyword,
                    indexes=[],
                    status="error",
                    conflict=conflict,
                )

        indexes = [
            AnchorIndex(
                author_name=candidate.author_name,
                question_title=candidate.question_title,
                answer_url=candidate.answer_url,
            )
            for candidate in candidates[: self._limit]
        ]
        return AnchorIndexResult(
            keywords=keywords,
            used_keyword=used_keyword,
            indexes=indexes,
            status="matched" if indexes else "no_match",
            conflict=conflict,
        )

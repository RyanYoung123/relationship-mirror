"""Static lived-experience anchors with a hard license boundary.

Anchors point at real people's accounts of similar situations. The MVP never
retrieves or generates them at runtime: a fixed JSON file is loaded into an
:class:`AnchorRepository`, and only entries whose ``license_status`` is
``licensed`` may ever leave that repository. Unlicensed and pending entries
stay visible to reviewers but never reach an API response or a rendered card.
"""

import json
import logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from mirror_api.interpretation import SCENE_TAGS
from mirror_api.schemas import AnchorCard, AnchorMatch, Perspective

__all__ = [
    "LICENSED",
    "AnchorEntry",
    "AnchorRepository",
    "LicenseBoundaryError",
    "load_repository_with_fallback",
    "match_anchors",
    "to_card",
]

LICENSED: Literal["licensed"] = "licensed"

LicenseStatus = Literal["licensed", "unlicensed", "pending"]

logger = logging.getLogger(__name__)


class AnchorEntry(BaseModel):
    """One curated anchor as stored on disk, including review metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1)
    author: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    published_at: date
    upvotes: int = Field(ge=0)
    license_status: LicenseStatus
    scene_tags: tuple[str, ...]
    consultation_open: bool
    is_consult_open: bool = False
    consult_url: str = ""
    reviewed_at: date

    @field_validator("scene_tags")
    @classmethod
    def _validate_scene_tags(cls, tags: tuple[str, ...]) -> tuple[str, ...]:
        unknown = [tag for tag in tags if tag not in SCENE_TAGS]
        if unknown:
            raise ValueError(
                f"未知场景标签：{'、'.join(unknown)}；"
                f"允许值：{'、'.join(SCENE_TAGS)}。"
            )

        return tags


class FlatAnchorEntry(BaseModel):
    """One flat record produced by the Zhihu sync script."""

    model_config = ConfigDict(extra="ignore")

    author_name: str = Field(min_length=1)
    post_url: str = Field(min_length=1)
    content: str = Field(min_length=1)
    is_consult_open: bool = False
    consult_url: str = ""
    license_status: LicenseStatus = "pending"
    scene_tags: tuple[str, ...] = ()
    published_at: date | None = None
    upvotes: int = Field(default=0, ge=0)
    reviewed_at: date | None = None

    @field_validator("scene_tags")
    @classmethod
    def _validate_scene_tags(cls, tags: tuple[str, ...]) -> tuple[str, ...]:
        unknown = [tag for tag in tags if tag not in SCENE_TAGS]
        if unknown:
            raise ValueError(
                f"未知场景标签：{'、'.join(unknown)}；"
                f"允许值：{'、'.join(SCENE_TAGS)}。"
            )

        return tags

    @field_validator("published_at", "reviewed_at", mode="before")
    @classmethod
    def _blank_date_to_none(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        return value

    def to_entry(self, index: int) -> AnchorEntry:
        today = date.today()
        return AnchorEntry(
            id=f"zhihu-{index + 1}",
            excerpt=self.content,
            author=self.author_name,
            source_url=self.post_url,
            published_at=self.published_at or today,
            upvotes=self.upvotes,
            license_status=self.license_status,
            scene_tags=self.scene_tags,
            consultation_open=self.is_consult_open,
            is_consult_open=self.is_consult_open,
            consult_url=self.consult_url,
            reviewed_at=self.reviewed_at or today,
        )


class LicenseBoundaryError(ValueError):
    """Raised when an entry without a license is about to be rendered."""


def _is_flat_item(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    return (
        ("author_name" in item or "post_url" in item or "content" in item)
        and "excerpt" not in item
    )


def _parse_legacy(raw: list[Any], data_path: Path) -> list[AnchorEntry]:
    entries: list[AnchorEntry] = []
    for index, item in enumerate(raw):
        try:
            entry = AnchorEntry.model_validate(item)
        except ValidationError as exc:
            raise ValueError(
                f"锚点数据文件 {data_path} 第 {index + 1} 条记录无效：{exc}"
            ) from exc
        if not entry.scene_tags:
            raise ValueError(
                f"锚点数据文件 {data_path} 第 {index + 1} 条记录缺少场景标签。"
            )
        entries.append(entry)
    return entries


def _parse_flat(raw: list[Any], data_path: Path) -> list[AnchorEntry]:
    entries: list[AnchorEntry] = []
    for index, item in enumerate(raw):
        try:
            flat = FlatAnchorEntry.model_validate(item)
        except ValidationError as exc:
            raise ValueError(
                f"锚点数据文件 {data_path} 第 {index + 1} 条扁平记录无效：{exc}"
            ) from exc
        entries.append(flat.to_entry(index))
    return entries


def _reject_duplicate_ids(entries: Sequence[AnchorEntry], data_path: Path) -> None:
    first_seen: dict[str, int] = {}
    for index, entry in enumerate(entries):
        if entry.id in first_seen:
            raise ValueError(
                f"锚点数据文件 {data_path} 第 {index + 1} 条记录与第 "
                f"{first_seen[entry.id] + 1} 条重复 id：{entry.id}"
            )
        first_seen[entry.id] = index


class AnchorRepository:
    """Immutable view over the static anchor dataset."""

    def __init__(self, entries: Sequence[AnchorEntry]) -> None:
        self._entries: tuple[AnchorEntry, ...] = tuple(entries)

    @classmethod
    def from_file(cls, path: Path) -> "AnchorRepository":
        data_path = Path(path)
        try:
            raw = json.loads(data_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"锚点数据文件不是合法 JSON：{data_path}（{exc}）"
            ) from exc
        if not isinstance(raw, list):
            raise TypeError(f"锚点数据文件必须是 JSON 数组：{data_path}")

        if raw and _is_flat_item(raw[0]):
            entries = _parse_flat(raw, data_path)
        else:
            entries = _parse_legacy(raw, data_path)

        _reject_duplicate_ids(entries, data_path)
        return cls(entries)

    @classmethod
    def from_entries(cls, entries: Sequence[AnchorEntry]) -> "AnchorRepository":
        return cls(entries)

    @classmethod
    def empty(cls) -> "AnchorRepository":
        return cls([])

    def all_entries(self) -> list[AnchorEntry]:
        """Return a copy for review/debug tooling only.

        Never serialize this to an API response: entries may be ``pending`` or
        ``unlicensed``. Render through :meth:`match` + :func:`to_card` instead.
        """
        return list(self._entries)

    def match(self, scene_tags: Sequence[str], limit: int = 1) -> list[AnchorEntry]:
        """Return licensed anchors sharing a tag, most upvoted first.

        Equal vote counts are ordered by anchor id so results are stable.
        """
        wanted = set(scene_tags)
        if not wanted or limit <= 0:
            return []

        candidates = [
            entry
            for entry in self._entries
            if entry.license_status == LICENSED and wanted.intersection(entry.scene_tags)
        ]
        candidates.sort(key=lambda entry: (-entry.upvotes, entry.id))
        return candidates[:limit]


def load_repository_with_fallback(
    primary: Path, fallback: Path
) -> AnchorRepository:
    """Load ``primary`` then ``fallback``; use an empty repository if both fail."""
    candidates = (
        [Path(primary)]
        if Path(primary) == Path(fallback)
        else [Path(primary), Path(fallback)]
    )
    for candidate in candidates:
        try:
            return AnchorRepository.from_file(candidate)
        except (OSError, ValueError, TypeError) as exc:
            logger.error(
                "锚点数据加载失败：%s（%s）", candidate, type(exc).__name__
            )
    return AnchorRepository.empty()


def to_card(entry: AnchorEntry) -> AnchorCard:
    """Convert a stored entry into the public response contract."""
    if entry.license_status != LICENSED:
        raise LicenseBoundaryError(
            f"锚点 {entry.id} 未取得授权，不得离开仓库边界。"
        )

    return AnchorCard(
        id=entry.id,
        excerpt=entry.excerpt,
        author=entry.author,
        source_url=entry.source_url,
        published_at=entry.published_at,
        upvotes=entry.upvotes,
        license_status=entry.license_status,
        scene_tags=list(entry.scene_tags),
        consultation_open=entry.consultation_open or entry.is_consult_open,
        is_consult_open=entry.is_consult_open or entry.consultation_open,
        consult_url=entry.consult_url,
    )


def match_anchors(
    perspectives: Sequence[Perspective],
    repo: AnchorRepository,
) -> list[AnchorMatch]:
    """Attach at most one licensed anchor to each perspective."""
    matches: list[AnchorMatch] = []

    for perspective in perspectives:
        found = repo.match(perspective.scene_tags, limit=1)
        if not found:
            continue
        matches.append(
            AnchorMatch(perspective_id=perspective.id, anchor=to_card(found[0]))
        )

    return matches

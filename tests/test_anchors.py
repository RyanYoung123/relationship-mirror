"""Contract tests for the static anchor library and its license boundary."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from mirror_api.anchors import (
    AnchorEntry,
    AnchorRepository,
    LicenseBoundaryError,
    match_anchors,
    to_card,
)
from mirror_api.interpretation import SCENE_TAGS
from mirror_api.schemas import AnchorCard, Perspective

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "src" / "mirror_api" / "data" / "anchors.json"
FIXTURE = ROOT / "fixtures" / "anchors_licensed.json"


def fixture_entries() -> list[AnchorEntry]:
    return AnchorRepository.from_file(FIXTURE).all_entries()


def perspective(perspective_id: str, scene_tags: list[str]) -> Perspective:
    return Perspective(
        id=perspective_id,
        text="对方可能只是需要一些空间",
        evidence_ids=["E-001"],
        confidence="medium",
        unsupported=False,
        scene_tags=scene_tags,
        boundary_notice="这是基于有限信息的推演，不是事实。",
    )


def entry(
    anchor_id: str,
    *,
    scene_tags: tuple[str, ...],
    upvotes: int,
    license_status: str = "licensed",
    consultation_open: bool = True,
    is_consult_open: bool = False,
    consult_url: str = "",
) -> AnchorEntry:
    return AnchorEntry(
        id=anchor_id,
        excerpt=f"{anchor_id} 的演示原文",
        author="演示作者",
        source_url=f"https://example.com/{anchor_id}",
        published_at=date(2024, 1, 1),
        upvotes=upvotes,
        license_status=license_status,
        scene_tags=scene_tags,
        consultation_open=consultation_open,
        is_consult_open=is_consult_open,
        consult_url=consult_url,
        reviewed_at=date(2026, 11, 11),
    )


def raw_entry(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "id": "anchor-a",
        "excerpt": "演示原文",
        "author": "演示作者",
        "source_url": "https://example.com/anchor-a",
        "published_at": "2024-01-01",
        "upvotes": 1,
        "license_status": "licensed",
        "scene_tags": ["已读不回"],
        "consultation_open": True,
        "reviewed_at": "2026-11-11",
    }
    row.update(overrides)
    return row


def test_dataset_has_three_to_five_complete_entries():
    repo = AnchorRepository.from_file(DATA)
    assert 3 <= len(repo.all_entries()) <= 5
    for e in repo.all_entries():
        assert e.excerpt and e.author and e.source_url and e.upvotes >= 0
        assert e.scene_tags and set(e.scene_tags) <= set(SCENE_TAGS)


def test_production_dataset_is_never_licensed():
    # No real authorization exists yet, so shipped data must stay invisible.
    entries = AnchorRepository.from_file(DATA).all_entries()
    assert {e.license_status for e in entries} <= {"pending", "unlicensed"}


def test_fixture_has_exactly_four_licensed_and_one_unlicensed():
    entries = fixture_entries()
    licensed = [e for e in entries if e.license_status == "licensed"]
    unlicensed = [e for e in entries if e.license_status == "unlicensed"]
    assert len(entries) == 5
    assert len(licensed) == 4
    assert len(unlicensed) == 1
    assert "未授权" in unlicensed[0].excerpt
    assert any(e.consultation_open is False for e in licensed)


def test_fixture_has_single_licensed_cold_violence_anchor():
    licensed = [
        e
        for e in fixture_entries()
        if e.license_status == "licensed" and "冷暴力" in e.scene_tags
    ]
    assert [e.id for e in licensed] == ["anchor-cold-violence"]


def test_unlicensed_entries_never_match():
    repo = AnchorRepository.from_entries(fixture_entries())
    cards = [to_card(e) for e in repo.match(["冷暴力"])]
    assert all(c.license_status == "licensed" for c in cards)
    assert all("未授权" not in c.excerpt for c in cards)


def test_license_filter_beats_upvotes():
    repo = AnchorRepository.from_entries(fixture_entries())
    assert [e.id for e in repo.match(["冷暴力"], limit=5)] == ["anchor-cold-violence"]


def test_scene_match_returns_anchor():
    repo = AnchorRepository.from_entries(fixture_entries())
    assert [e.id for e in repo.match(["冷暴力"])] == ["anchor-cold-violence"]


def test_no_overlap_returns_empty():
    assert AnchorRepository.from_entries(fixture_entries()).match(["边界不清"]) == []


def test_matching_is_sorted_by_upvotes_descending():
    repo = AnchorRepository.from_entries(
        [
            entry("anchor-low", scene_tags=("已读不回",), upvotes=10),
            entry("anchor-high", scene_tags=("已读不回",), upvotes=900),
            entry("anchor-mid", scene_tags=("已读不回",), upvotes=100),
        ]
    )
    assert [e.id for e in repo.match(["已读不回"], limit=3)] == [
        "anchor-high",
        "anchor-mid",
        "anchor-low",
    ]


def test_default_limit_is_one():
    repo = AnchorRepository.from_entries(
        [
            entry("anchor-a", scene_tags=("已读不回",), upvotes=1),
            entry("anchor-b", scene_tags=("已读不回",), upvotes=2),
        ]
    )
    assert [e.id for e in repo.match(["已读不回"])] == ["anchor-b"]


def test_limit_zero_returns_empty():
    repo = AnchorRepository.from_entries(
        [entry("anchor-a", scene_tags=("已读不回",), upvotes=1)]
    )
    assert repo.match(["已读不回"], limit=0) == []


def test_empty_scene_tags_match_nothing():
    repo = AnchorRepository.from_entries(
        [entry("anchor-a", scene_tags=("已读不回",), upvotes=1)]
    )
    assert repo.match([]) == []


def test_one_anchor_per_perspective():
    repo = AnchorRepository.from_entries(fixture_entries())
    matches = match_anchors(
        [perspective("P-001", ["冷暴力"]), perspective("P-002", ["冷暴力"])],
        repo,
    )
    assert len(matches) == 2
    assert {m.perspective_id for m in matches} == {"P-001", "P-002"}


def test_match_anchors_skips_perspectives_without_match():
    repo = AnchorRepository.from_entries(fixture_entries())
    matches = match_anchors(
        [
            perspective("P-001", ["边界不清"]),
            perspective("P-002", ["冷暴力"]),
            perspective("P-003", []),
        ],
        repo,
    )
    assert [m.perspective_id for m in matches] == ["P-002"]


def test_match_anchors_output_contains_no_unlicensed_data():
    repo = AnchorRepository.from_entries(fixture_entries())
    matches = match_anchors([perspective("P-001", ["冷暴力"])], repo)
    payload = json.dumps(
        [m.model_dump(mode="json") for m in matches], ensure_ascii=False
    )
    assert "anchor-unlicensed" not in payload
    assert "未授权" not in payload


def test_to_card_maps_every_display_field():
    source = entry(
        "anchor-cold-violence",
        scene_tags=("冷暴力", "已读不回"),
        upvotes=1284,
        consultation_open=False,
    )
    card = to_card(source)
    assert isinstance(card, AnchorCard)
    assert card.model_dump() == {
        "id": "anchor-cold-violence",
        "excerpt": "anchor-cold-violence 的演示原文",
        "author": "演示作者",
        "source_url": "https://example.com/anchor-cold-violence",
        "published_at": date(2024, 1, 1),
        "upvotes": 1284,
        "license_status": "licensed",
        "scene_tags": ["冷暴力", "已读不回"],
        "consultation_open": False,
        "is_consult_open": False,
        "consult_url": "",
    }


@pytest.mark.parametrize("license_status", ["unlicensed", "pending"])
def test_to_card_refuses_unlicensed_entries(license_status):
    source = entry(
        "anchor-hidden",
        scene_tags=("冷暴力",),
        upvotes=1,
        license_status=license_status,
    )
    with pytest.raises(LicenseBoundaryError):
        to_card(source)


def test_from_entries_takes_a_snapshot():
    entries = [entry("anchor-a", scene_tags=("已读不回",), upvotes=1)]
    repo = AnchorRepository.from_entries(entries)
    entries.append(entry("anchor-b", scene_tags=("已读不回",), upvotes=2))
    assert [e.id for e in repo.all_entries()] == ["anchor-a"]
    repo.all_entries().append(entry("anchor-c", scene_tags=("已读不回",), upvotes=3))
    assert [e.id for e in repo.all_entries()] == ["anchor-a"]


def test_dates_are_parsed_from_json():
    first = fixture_entries()[0]
    assert first.published_at == date(2023, 5, 12)
    assert first.reviewed_at == date(2026, 11, 11)


def test_scene_tags_are_stored_as_tuples():
    assert isinstance(fixture_entries()[0].scene_tags, tuple)


def test_whitelisted_scene_tags_are_accepted():
    anchor = entry(
        "anchor-whitelist", scene_tags=("冷暴力", "已读不回"), upvotes=1
    )
    assert anchor.scene_tags == ("冷暴力", "已读不回")


def test_unknown_scene_tag_is_rejected():
    with pytest.raises(ValidationError, match="读心术"):
        entry("anchor-typo", scene_tags=("冷暴力", "读心术"), upvotes=1)


def test_empty_scene_tags_are_rejected_for_legacy_dataset(tmp_path):
    path = tmp_path / "anchors.json"
    path.write_text(
        json.dumps([raw_entry(scene_tags=[])], ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="缺少场景标签"):
        AnchorRepository.from_file(path)


def test_duplicate_ids_are_rejected_with_the_colliding_id(tmp_path):
    path = tmp_path / "anchors.json"
    path.write_text(
        json.dumps([raw_entry(), raw_entry()], ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="anchor-a"):
        AnchorRepository.from_file(path)


def test_non_array_file_is_rejected_with_path_context(tmp_path):
    path = tmp_path / "anchors.json"
    path.write_text(json.dumps({"anchors": []}), encoding="utf-8")
    with pytest.raises(TypeError) as excinfo:
        AnchorRepository.from_file(path)
    assert str(path) in str(excinfo.value)


def test_malformed_json_is_rejected_with_path_context(tmp_path):
    path = tmp_path / "anchors.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError) as excinfo:
        AnchorRepository.from_file(path)
    assert str(path) in str(excinfo.value)


def test_invalid_row_error_includes_file_and_row_index(tmp_path):
    path = tmp_path / "anchors.json"
    path.write_text(
        json.dumps([raw_entry(scene_tags=["读心术"])], ensure_ascii=False),
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as excinfo:
        AnchorRepository.from_file(path)
    message = str(excinfo.value)
    assert str(path) in message
    assert "第 1 条" in message
    assert "读心术" in message

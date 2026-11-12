import pytest

from mirror_api.interpretation import (
    BOUNDARY_NOTICE,
    SCENE_TAGS,
    InterpretationShapeError,
    RawPerspective,
    normalize_perspectives,
)
from mirror_api.schemas import Fact, Perspective


@pytest.fixture
def facts() -> list[Fact]:
    return [
        Fact(id="E-001", fact="我发了三条消息"),
        Fact(id="E-002", fact="对方没有回复"),
    ]


def two_raw() -> list[RawPerspective]:
    return [
        RawPerspective(text="a", evidence_ids=["E-001"]),
        RawPerspective(text="b", evidence_ids=["E-002"]),
    ]


def test_unknown_evidence_is_stripped(facts):
    raw = [RawPerspective(text="a", evidence_ids=["E-001", "E-999"]), RawPerspective(text="b")]
    p = normalize_perspectives(raw, facts)[0]
    assert p.evidence_ids == ["E-001"]
    assert p.unsupported is False


def test_no_valid_evidence_forces_unsupported(facts):
    raw = [RawPerspective(text="他每次都是这样"), RawPerspective(text="另一个视角")]
    p = normalize_perspectives(raw, facts)[0]
    assert p.evidence_ids == [] and p.unsupported is True


def test_boundary_notice_is_injected(facts):
    result = normalize_perspectives(two_raw(), facts)
    assert all(p.boundary_notice == BOUNDARY_NOTICE for p in result)


def test_scene_tags_are_filtered_to_whitelist(facts):
    raw = [RawPerspective(text="a", scene_tags=["冷暴力", "读心术"]), RawPerspective(text="b")]
    assert normalize_perspectives(raw, facts)[0].scene_tags == ["冷暴力"]


def test_four_perspectives_are_truncated_to_three(facts):
    assert len(normalize_perspectives([RawPerspective(text=str(i)) for i in range(4)], facts)) == 3


def test_one_perspective_raises_for_retry(facts):
    with pytest.raises(InterpretationShapeError):
        normalize_perspectives([RawPerspective(text="only")], facts)


def test_ids_are_assigned_p001_onwards(facts):
    assert [p.id for p in normalize_perspectives(two_raw(), facts)] == ["P-001", "P-002"]


def test_boundary_notice_matches_global_constraints():
    assert BOUNDARY_NOTICE == "这是基于有限信息的推演，不是事实。"


def test_scene_tags_whitelist_matches_global_constraints():
    assert SCENE_TAGS == (
        "冷暴力",
        "已读不回",
        "长期忽视",
        "争吵后沉默",
        "边界不清",
        "反复猜疑",
    )


def test_zero_perspectives_raise_for_retry(facts):
    with pytest.raises(InterpretationShapeError):
        normalize_perspectives([], facts)


def test_three_perspectives_are_kept(facts):
    raw = [RawPerspective(text=str(i), evidence_ids=["E-001"]) for i in range(3)]
    assert len(normalize_perspectives(raw, facts)) == 3


def test_truncation_keeps_the_first_three(facts):
    raw = [RawPerspective(text=str(i), evidence_ids=["E-001"]) for i in range(5)]
    assert [p.text for p in normalize_perspectives(raw, facts)] == ["0", "1", "2"]


def test_output_is_perspective_schema(facts):
    result = normalize_perspectives(two_raw(), facts)
    assert all(isinstance(p, Perspective) for p in result)


def test_optional_fields_may_be_omitted(facts):
    # Controller ruling R3: model output omitting optional fields must be accepted.
    raw = [RawPerspective(text="a"), RawPerspective(text="b")]
    result = normalize_perspectives(raw, facts)
    assert [p.confidence for p in result] == ["medium", "medium"]
    assert all(p.scene_tags == [] for p in result)


def test_extra_fields_are_ignored(facts):
    raw = [
        RawPerspective(text="a", evidence_ids=["E-001"], unexpected="ignored"),
        RawPerspective(text="b", evidence_ids=["E-002"]),
    ]
    assert normalize_perspectives(raw, facts)[0].text == "a"


def test_confidence_is_preserved(facts):
    raw = [
        RawPerspective(text="a", evidence_ids=["E-001"], confidence="high"),
        RawPerspective(text="b", evidence_ids=["E-002"], confidence="low"),
    ]
    assert [p.confidence for p in normalize_perspectives(raw, facts)] == ["high", "low"]


def test_evidence_ids_are_deduped_preserving_order(facts):
    raw = [
        RawPerspective(text="a", evidence_ids=["E-002", "E-001", "E-002"]),
        RawPerspective(text="b", evidence_ids=["E-001"]),
    ]
    assert normalize_perspectives(raw, facts)[0].evidence_ids == ["E-002", "E-001"]


def test_raw_unsupported_flag_is_preserved(facts):
    raw = [
        RawPerspective(text="a", evidence_ids=["E-001"], unsupported=True),
        RawPerspective(text="b", evidence_ids=["E-002"]),
    ]
    assert normalize_perspectives(raw, facts)[0].unsupported is True


def test_scene_tags_are_deduped_preserving_order(facts):
    raw = [
        RawPerspective(text="a", scene_tags=["冷暴力", "已读不回", "冷暴力", "读心术"]),
        RawPerspective(text="b"),
    ]
    assert normalize_perspectives(raw, facts)[0].scene_tags == ["冷暴力", "已读不回"]


def test_no_facts_marks_every_perspective_unsupported():
    raw = [RawPerspective(text="a", evidence_ids=["E-001"]), RawPerspective(text="b")]
    result = normalize_perspectives(raw, [])
    assert all(p.evidence_ids == [] and p.unsupported is True for p in result)


def test_evidence_can_ground_multiple_perspectives(facts):
    raw = [
        RawPerspective(text="a", evidence_ids=["E-001"]),
        RawPerspective(text="b", evidence_ids=["E-001"]),
    ]
    result = normalize_perspectives(raw, facts)
    assert [p.evidence_ids for p in result] == [["E-001"], ["E-001"]]

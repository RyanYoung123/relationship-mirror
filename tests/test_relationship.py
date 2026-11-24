"""Relationship context detection, validation, and other-relation mapping."""

from mirror_api.relationship import (
    NEEDS_RELATIONSHIP_MESSAGE,
    RelationshipContext,
    detect_relationship,
    map_other_relationship,
    resolve_relationship,
)


def test_detects_explicit_boyfriend_in_facts():
    context = detect_relationship("男朋友一直没有回复", "我觉得他不在乎我")

    assert context == RelationshipContext("romantic", "男朋友")


def test_uses_thoughts_when_facts_only_have_pronouns():
    context = detect_relationship("他一直没有回复", "我男朋友是不是不在乎我")

    assert context == RelationshipContext("romantic", "男朋友")


def test_returns_none_when_only_pronouns():
    assert detect_relationship("他一直没有回复", "我觉得他不在乎我") is None


def test_ambiguous_relationship_returns_none():
    assert detect_relationship("同事和男朋友都没有回复", "") is None


def test_explicit_unknown_is_allowed():
    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type="unknown",
        relationship_subject=None,
    )

    assert context == RelationshipContext("unknown", None)


def test_known_type_without_subject_uses_canonical_subject():
    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type="romantic",
        relationship_subject=None,
    )

    assert context == RelationshipContext("romantic", "伴侣")


def test_other_relation_maps_to_known_type():
    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type="other",
        relationship_subject="婆婆",
    )

    assert context == RelationshipContext("family", "婆婆")
    assert map_other_relationship("婆婆") == "family"
    assert map_other_relationship("前男友") == "romantic"


def test_other_relation_without_mapping_is_unknown():
    context = resolve_relationship(
        facts="他一直没有回复",
        thoughts="",
        relationship_type="other",
        relationship_subject="神秘人",
    )

    assert context == RelationshipContext("unknown", "神秘人")
    assert map_other_relationship("神秘人") == "unknown"


def test_other_relation_requires_text():
    assert (
        resolve_relationship(
            facts="他一直没有回复",
            thoughts="",
            relationship_type="other",
            relationship_subject="   ",
        )
        is None
    )


def test_needs_relationship_message_is_stable():
    assert NEEDS_RELATIONSHIP_MESSAGE

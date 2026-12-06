"""Relationship context detection, validation, and other-relation mapping."""

from mirror_api.relationship import (
    NEEDS_RELATIONSHIP_MESSAGE,
    RelationshipContext,
    detect_relationship,
    map_other_relationship,
    resolve_relationship,
    topic_for_relationship,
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


def test_comparison_does_not_become_friend():
    facts = (
        "昨天晚上我发烧到 38 度，给他发微信想让他下班顺路带盒退烧药。"
        "他隔了 3 个小时才回，说刚在打游戏没看手机。"
        "结果今天中午，他发小给他发消息说电脑坏了，他立刻秒回。"
    )
    thoughts = (
        "我觉得他根本不爱我。我生病了他不管，去打游戏；别人电脑坏了，他跑得比谁都快。"
        "这就是典型的双标，说明我在他心里连个普通朋友都不如。"
    )

    assert detect_relationship(facts, thoughts) is None


def test_third_party_friend_is_not_user_relationship():
    assert detect_relationship("他发小给他发消息说电脑坏了", "") is None
    assert detect_relationship("他朋友让他去修电脑", "") is None


def test_first_person_and_copula_are_high_confidence():
    assert detect_relationship("我男朋友一直没有回复", "") == RelationshipContext(
        "romantic", "男朋友"
    )
    assert detect_relationship("他是我男朋友", "") == RelationshipContext(
        "romantic", "男朋友"
    )


def test_borrow_from_close_friend_is_high_confidence():
    facts = (
        "我半年前借给好朋友 5000 块钱，他说下个月就还。"
        "昨天我发微信问能不能把钱还我。"
    )

    assert detect_relationship(facts, "") == RelationshipContext("friend", "好朋友")


def test_role_target_beats_bystander():
    facts = (
        "同组的老员工直接抢在我前面发言。"
        "领导听了频频点头，我一句话都没插上。"
    )

    assert detect_relationship(facts, "") == RelationshipContext("work", "老员工")


def test_third_party_close_friend_is_not_user_relationship():
    assert detect_relationship("他的好朋友让他去修电脑", "") is None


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


def test_conflict_domain_takes_priority_over_relationship_topic():
    assert (
        topic_for_relationship(RelationshipContext("friend", "朋友"), "debt")
        == "friend_debt"
    )
    assert (
        topic_for_relationship(RelationshipContext("work", "同事"), "work_credit")
        == "work_credit"
    )


def test_other_conflict_domains_use_relationship_topic():
    assert (
        topic_for_relationship(RelationshipContext("romantic", "伴侣"), "no_reply")
        == "romantic"
    )
    assert topic_for_relationship(RelationshipContext("work", "同事")) == "work"
    assert topic_for_relationship(RelationshipContext("friend", "朋友"), None) == "friend"


def test_unknown_relationship_has_no_topic_even_with_conflict():
    assert topic_for_relationship(RelationshipContext("unknown", None), "debt") is None
    assert topic_for_relationship(None, "debt") is None

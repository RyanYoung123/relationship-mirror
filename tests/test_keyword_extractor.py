"""Deterministic concrete keyword extraction for Zhihu CLI search."""

from mirror_api.conflict_domain import conflict_from_keywords
from mirror_api.keyword_extractor import extract_keywords
from mirror_api.schemas import Fact, Perspective


def fact(text: str, fact_id: str = "E-001") -> Fact:
    return Fact(id=fact_id, fact=text)


def perspective(scene_tags: list[str], perspective_id: str = "P-001") -> Perspective:
    return Perspective(
        id=perspective_id,
        text="对方可能只是需要一些空间",
        evidence_ids=["E-001"],
        confidence="medium",
        unsupported=False,
        scene_tags=scene_tags,
        boundary_notice="这是基于有限信息的推演，不是事实。",
    )


def test_extracts_subject_and_behavior_for_workplace():
    keywords = extract_keywords(
        [fact("同事抢了我的项目功劳")],
        [perspective(["边界不清"])],
    )

    assert keywords == ["同事 抢功"]
    assert "边界" not in keywords


def test_extracts_parents_belittle():
    keywords = extract_keywords(
        [fact("父母总是否定我、贬低我")],
        [perspective(["边界不清"])],
    )

    assert keywords == ["父母 贬低"]
    assert "家庭沟通" not in keywords
    assert "边界" not in keywords


def test_extracts_boyfriend_no_reply():
    keywords = extract_keywords(
        [fact("男朋友不回消息")],
        [perspective([])],
    )

    assert keywords == ["男朋友 不回消息"]


def test_object_busy_no_reply_preserves_subject():
    keywords = extract_keywords(
        [fact("对象因为太忙而没回消息")],
        [perspective([])],
    )

    assert keywords == ["对象 不回消息"]


def test_partner_dismissive():
    assert extract_keywords([fact("伴侣最近很敷衍")], []) == ["伴侣 敷衍"]


def test_boyfriend_missed_reply_colloquial_term():
    assert extract_keywords([fact("男朋友没回消息")], []) == [
        "男朋友 不回消息"
    ]


def test_relationship_subject_overrides_pronoun():
    assert extract_keywords(
        [fact("他一直没有回复")],
        [],
        relationship_subject="男朋友",
    ) == ["男朋友 不回消息"]


def test_relationship_subject_preserves_other_label():
    assert extract_keywords(
        [fact("他一直没有回复")],
        [],
        relationship_subject="婆婆",
    ) == ["婆婆 不回消息"]


def test_preserves_subject_for_leader():
    assert extract_keywords([fact("领导在会上否定了我")], []) == ["领导 否定"]


def test_no_subject_uses_behavior_only():
    assert extract_keywords([fact("对方冷暴力")], []) == ["冷暴力"]


def test_abstract_only_returns_empty():
    assert extract_keywords([fact("我们之间没有边界")], []) == []


def test_abstract_terms_never_enter_output():
    keywords = extract_keywords([fact("沟通、内耗、边界、情绪")], [])

    assert keywords == []


def test_dedupes_and_caps_at_three():
    facts = [
        fact("同事抢了我的项目功劳", "E-001"),
        fact("父母总是否定我、贬低我", "E-002"),
        fact("领导在会上否定了我", "E-003"),
        fact("男朋友不回消息", "E-004"),
    ]

    keywords = extract_keywords(facts, [])

    assert len(keywords) == 3
    assert len(set(keywords)) == 3


def test_never_returns_raw_fact_text():
    raw = "他今天说了一句很长的话，我记不清了"

    keywords = extract_keywords([fact(raw)], [])

    assert keywords == []
    assert raw not in keywords


def test_extracts_friend_debt_and_normalizes_subject():
    facts = [
        fact("我半年前借给好朋友 5000 块钱，他说下个月就还"),
        fact("昨天我发微信问能不能把钱还我"),
        fact("他说最近手头紧，我又不是不还你"),
    ]

    assert extract_keywords(facts, [], relationship_subject="好朋友") == [
        "朋友 借钱不还"
    ]


def test_deterministic_keywords_map_to_conflict_domains():
    debt = extract_keywords(
        [
            fact("我半年前借给好朋友 5000 块钱"),
            fact("昨天我发微信问能不能把钱还我"),
        ],
        [],
        relationship_subject="好朋友",
    )
    credit = extract_keywords(
        [fact("同事抢了我的项目功劳")],
        [],
    )

    assert conflict_from_keywords(debt) == "debt"
    assert conflict_from_keywords(credit) == "work_credit"
    assert conflict_from_keywords(["伴侣 不回消息"]) is None
    assert conflict_from_keywords([]) is None


def test_extracts_workplace_credit_theft_and_normalizes_subject():
    facts = [
        fact("同组的老员工直接抢在我前面发言"),
        fact("他说方案框架是他搭的，细节让新人补充"),
        fact("领导听了频频点头"),
    ]

    assert extract_keywords(facts, [], relationship_subject="老员工") == [
        "同事 抢功"
    ]


def test_repayment_without_conflict_is_not_debt():
    facts = [fact("我借给朋友 5000 块钱，他按时还了")]

    assert extract_keywords(facts, []) == []


def test_sharing_a_framework_is_not_credit_theft():
    facts = [fact("同事分享了方案框架，我也补充了细节")]

    assert extract_keywords(facts, []) == []


def test_empty_inputs_return_empty_list():
    assert extract_keywords([], []) == []

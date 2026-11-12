import pytest

from mirror_api.intake import (
    EMPTY_FACTS_MESSAGE,
    INFERENCE_TERMS,
    IntakeDecision,
    build_inference_hint,
    find_inference_terms,
    validate_intake,
)


def test_inference_flag():
    decision = validate_intake("他故意不理我", "我觉得他烦我")
    assert decision.kind == "needs_revision"
    assert [t.term for t in decision.flagged_terms] == ["故意"]
    assert (
        decision.flagged_terms[0].hint
        == "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）"
    )


def test_inference_offsets_point_at_term():
    term = find_inference_terms("他故意不理我")[0]
    assert "他故意不理我"[term.start : term.end] == "故意"


def test_oral_inference_phrase():
    assert [t.term for t in find_inference_terms("他就是不想回我")] == ["就是不想"]


def test_thoughts_are_not_scanned():
    assert validate_intake("我发了三条消息", "他故意冷落我，从来不在乎我").kind == "ok"


def test_empty_facts():
    decision = validate_intake("   \n", "我觉得他不在乎我")
    assert decision.kind == "empty_facts"
    assert decision.message == "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"


def test_emoji_only_facts_is_empty():
    assert validate_intake("🙂🙂", "我很难受").kind == "empty_facts"


def test_lexicon_matches_reviewed_set():
    assert len(INFERENCE_TERMS) == len(set(INFERENCE_TERMS))
    assert set(INFERENCE_TERMS) == {
        "故意",
        "根本",
        "从来",
        "总是",
        "每次",
        "就是不想",
        "不在乎",
        "不爱",
        "冷暴力",
        "控制欲",
        "敷衍",
        "嫌弃",
        "报复",
        "针对我",
        "看不起",
        "小题大做",
        "情绪化",
        "自私",
        "冷漠",
        "生气",
        "愤怒",
        "情绪失控",
        "在乎",
        "测试",
    }


@pytest.mark.parametrize("term", INFERENCE_TERMS)
def test_each_lexicon_entry_is_detected(term):
    matches = find_inference_terms(f"他{term}我")

    assert matches
    assert matches[0].term == term
    assert f"他{term}我"[matches[0].start : matches[0].end] == term


def test_matches_follow_order_of_appearance():
    text = "他根本不在乎我，每次都敷衍我"
    matches = find_inference_terms(text)

    assert [match.term for match in matches] == ["根本", "不在乎", "每次", "敷衍"]
    assert all(text[match.start : match.end] == match.term for match in matches)


def test_longest_term_wins_at_same_position():
    assert [match.term for match in find_inference_terms("他不在乎我")] == ["不在乎"]


def test_attitude_term_is_flagged_from_controller_ruling():
    assert [match.term for match in find_inference_terms("他在乎你")] == ["在乎"]


def test_testing_term_is_flagged_from_controller_ruling():
    assert [match.term for match in find_inference_terms("他在测试我")] == ["测试"]


def test_hint_is_verbatim():
    assert (
        build_inference_hint("故意")
        == "‘故意’是推断，请只填写可观察到的行为（例如：我发了三条消息，对方没有回复）"
    )


def test_every_match_carries_its_hint():
    matches = find_inference_terms("他总是生气")

    assert [match.term for match in matches] == ["总是", "生气"]
    assert all(match.hint == build_inference_hint(match.term) for match in matches)


def test_needs_revision_message_is_first_hit_hint():
    decision = validate_intake("他总是敷衍我", "")

    assert decision.kind == "needs_revision"
    assert [match.term for match in decision.flagged_terms] == ["总是", "敷衍"]
    assert decision.message == build_inference_hint("总是")


def test_ok_decision_has_no_message_or_flags():
    decision = validate_intake("我发了三条消息，对方没有回复", "")

    assert decision.kind == "ok"
    assert decision.message == ""
    assert decision.flagged_terms == ()


@pytest.mark.parametrize("facts", ["", "   ", "\n\t ", "……", "！！！"])
def test_blank_or_wordless_facts_are_empty(facts):
    decision = validate_intake(facts, "我觉得他冷漠")

    assert decision.kind == "empty_facts"
    assert decision.message == EMPTY_FACTS_MESSAGE


def test_empty_facts_message_is_verbatim():
    assert EMPTY_FACTS_MESSAGE == "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"


def test_decision_defaults():
    decision = IntakeDecision(kind="ok")

    assert decision.message == ""
    assert decision.flagged_terms == ()

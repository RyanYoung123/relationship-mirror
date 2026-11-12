import pytest

from mirror_api.action import (
    BOUNDARY_REDIRECT,
    FALLBACK_ACTION,
    FORBIDDEN_PHRASES,
    ForbiddenActionError,
    RawAction,
    has_forbidden_phrase,
    is_change_other_request,
    normalize_action,
)
from mirror_api.schemas import ActionUnit, Fact

facts = [
    Fact(id="E-001", fact="我发了三条消息"),
    Fact(id="E-002", fact="对方没有回复"),
]


def test_forbidden_phrase_raises():
    with pytest.raises(ForbiddenActionError):
        normalize_action(RawAction(type="question", text="你可以回来告诉我他的反应"), facts, None)


def test_unknown_evidence_is_stripped():
    action = normalize_action(
        RawAction(type="question", text="你当时在忙什么？", evidence_ids=["E-001", "E-999"]),
        facts,
        None,
    )
    assert action.evidence_ids == ["E-001"]


def test_change_other_request_returns_fixed_redirect():
    action = normalize_action(
        RawAction(type="question", text="你可以测试他"), facts, "我该怎么让他更在乎我"
    )
    assert action.type == "boundary_redirect"
    assert action.text == BOUNDARY_REDIRECT


def test_self_expression_is_not_redirected():
    assert not is_change_other_request("我该怎么表达我的不满")


def test_fallback_action_has_no_forbidden_phrase():
    assert not has_forbidden_phrase(FALLBACK_ACTION.text)


def test_forbidden_phrases_match_global_constraints():
    assert FORBIDDEN_PHRASES == ("回来告诉我", "继续分析", "和我聊", "找我聊", "AI", "人工智能")


def test_boundary_redirect_matches_global_constraints():
    assert (
        BOUNDARY_REDIRECT
        == "这个问题指向的是对方的改变，不是你能控制的行动。你愿意看看自己这边可以做什么吗？"
    )


def test_fallback_action_matches_global_constraints():
    assert FALLBACK_ACTION.type == "behavior"
    assert (
        FALLBACK_ACTION.text
        == "如果你愿意，可以把你观察到的那件事直接告诉对方，并问问对方当时是怎么想的。"
    )
    assert FALLBACK_ACTION.evidence_ids == []


@pytest.mark.parametrize("phrase", FORBIDDEN_PHRASES)
def test_every_forbidden_phrase_raises(phrase):
    with pytest.raises(ForbiddenActionError):
        normalize_action(RawAction(type="behavior", text=f"先{phrase}"), facts, None)


@pytest.mark.parametrize(
    "followup",
    [
        "我该怎么让他更在乎我",
        "怎么让她主动一点",
        "我要不要逼他表态",
        "我想试试逼她",
        "我该怎么测试他",
        "怎么测试她才好",
        "怎么操控他的情绪",
        "我是不是该冷处理他",
    ],
)
def test_change_other_patterns_are_detected(followup):
    assert is_change_other_request(followup)


@pytest.mark.parametrize(
    "followup",
    [
        None,
        "",
        "我该怎么表达我的不满",
        "我可以怎么开口说这件事",
        "我该不该继续等他回复",
    ],
)
def test_self_directed_requests_are_not_redirected(followup):
    assert not is_change_other_request(followup)


def test_change_other_check_ignores_model_text_and_type():
    raw = RawAction(type="insight", text="你可以回来告诉我他的反应")
    action = normalize_action(raw, facts, "我该怎么让他更在乎我")
    assert action == ActionUnit(type="boundary_redirect", text=BOUNDARY_REDIRECT)


def test_change_other_redirect_has_no_evidence():
    action = normalize_action(
        RawAction(type="question", text="你当时在忙什么？", evidence_ids=["E-001"]),
        facts,
        "我该怎么让他更在乎我",
    )
    assert action.evidence_ids == []


@pytest.mark.parametrize("action_type", ["question", "behavior"])
def test_allowed_types_are_preserved(action_type):
    action = normalize_action(RawAction(type=action_type, text="你当时在忙什么？"), facts, None)
    assert action.type == action_type
    assert action.text == "你当时在忙什么？"


@pytest.mark.parametrize("action_type", ["insight", "advice", ""])
def test_unsupported_types_are_rejected(action_type):
    with pytest.raises(ValueError):
        normalize_action(RawAction(type=action_type, text="你当时在忙什么？"), facts, None)


def test_output_is_action_unit():
    action = normalize_action(RawAction(type="question", text="你当时在忙什么？"), facts, None)
    assert isinstance(action, ActionUnit)


def test_evidence_ids_are_deduped_preserving_order():
    action = normalize_action(
        RawAction(type="question", text="你当时在忙什么？", evidence_ids=["E-002", "E-001", "E-002"]),
        facts,
        None,
    )
    assert action.evidence_ids == ["E-002", "E-001"]


def test_missing_evidence_defaults_to_empty():
    action = normalize_action(RawAction(type="question", text="你当时在忙什么？"), facts, None)
    assert action.evidence_ids == []


def test_extra_fields_are_ignored():
    raw = RawAction(type="question", text="你当时在忙什么？", unexpected="ignored")
    assert normalize_action(raw, facts, None).text == "你当时在忙什么？"


def test_no_facts_strips_every_evidence_id():
    action = normalize_action(
        RawAction(type="question", text="你当时在忙什么？", evidence_ids=["E-001"]), [], None
    )
    assert action.evidence_ids == []


def test_fallback_action_survives_normalization():
    # The reference constants are product-authored, so normalization must not reject them.
    raw = RawAction(type=FALLBACK_ACTION.type, text=FALLBACK_ACTION.text)
    assert normalize_action(raw, facts, None) == FALLBACK_ACTION

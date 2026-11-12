"""Contract tests for in-memory session fingerprints and stop-loss."""

from datetime import UTC, datetime, timedelta

from mirror_api.sessions import (
    STOP_LOSS_MESSAGE,
    SessionState,
    SessionStore,
    fingerprint,
    jaccard,
    new_session_id,
)

_NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
_OFFSET = {"seconds": 0}


def fixed_clock() -> datetime:
    return _NOW


def moving_clock() -> datetime:
    return _NOW + timedelta(seconds=_OFFSET["seconds"])


def advance(seconds: int) -> None:
    _OFFSET["seconds"] += seconds


def test_identical_text_similarity_is_one():
    assert jaccard(fingerprint("abc"), fingerprint("abc")) == 1.0


def test_similar_text_similarity_is_between_zero_and_one():
    score = jaccard(fingerprint("我发了三条消息，对方没有回复"), fingerprint("我发了三条消息，对方一直没有回复"))
    assert 0.0 < score < 1.0


def test_empty_fingerprints_have_zero_similarity():
    assert jaccard(frozenset(), fingerprint("abc")) == 0.0
    assert jaccard(fingerprint("   "), fingerprint("   ")) == 0.0


def test_short_text_uses_the_whole_string():
    assert fingerprint("ab") == frozenset({hash("ab")})


def test_stop_loss_on_third_similar_submission():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    for _ in range(2):
        assert store.should_stop_loss(state, "我发了三条消息，对方没有回复") is False
        store.record_success(
            state, text="我发了三条消息，对方没有回复", action_text="问他在忙什么"
        )
    assert store.should_stop_loss(state, "我发了三条消息，对方没有回复。") is True


def test_first_two_submissions_are_never_stopped():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    assert store.should_stop_loss(state, "同一件事") is False
    store.record_success(state, text="同一件事", action_text="a")
    assert store.should_stop_loss(state, "同一件事") is False


def test_third_different_submission_is_not_stopped():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    store.record_success(state, text="我发了三条消息，对方没有回复", action_text="a")
    store.record_success(state, text="我发了三条消息，对方没有回复", action_text="a")
    assert store.should_stop_loss(state, "我们昨天一起吃饭，他说下周出差") is False


def test_threshold_is_configurable():
    strict = SessionStore(similarity_threshold=0.82, clock=fixed_clock)
    lenient = SessionStore(similarity_threshold=0.5, clock=fixed_clock)
    strict_state, lenient_state = strict.get_or_create("s1"), lenient.get_or_create("s2")
    for state in (strict_state, lenient_state):
        state.fingerprints = [fingerprint("abcde"), fingerprint("abcde")]
    assert strict.should_stop_loss(strict_state, "abcdef") is False
    assert lenient.should_stop_loss(lenient_state, "abcdef") is True


def test_fingerprint_does_not_store_text():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    store.record_success(state, text="敏感原文", action_text="a")
    assert "敏感原文" not in repr(state)


def test_record_success_keeps_previous_action_and_fingerprint():
    store = SessionStore(clock=fixed_clock)
    state = store.get_or_create("s1")
    store.record_success(state, text="第一件事", action_text="问他在忙什么")
    assert state.last_action == "问他在忙什么"
    assert len(state.fingerprints) == 1
    assert state.updated_at == fixed_clock()


def test_expired_session_is_removed():
    store = SessionStore(ttl_seconds=1, clock=moving_clock)
    store.get_or_create("s1")
    assert store.get("s1") is not None
    advance(2)
    assert store.get("s1") is None


def test_get_or_create_returns_the_same_state():
    store = SessionStore(clock=fixed_clock)
    assert store.get_or_create("s1") is store.get_or_create("s1")


def test_missing_session_returns_none():
    assert SessionStore(clock=fixed_clock).get("absent") is None


def test_reset_removes_session():
    store = SessionStore(clock=fixed_clock)
    store.get_or_create("s1")
    store.reset("s1")
    assert store.get("s1") is None


def test_new_session_id_is_unique_and_prefixed():
    first, second = new_session_id(), new_session_id()
    assert first != second
    assert first.startswith("s_")


def test_stop_loss_message_is_verbatim():
    assert STOP_LOSS_MESSAGE == (
        "我注意到，你围绕这件事分享了三次。作为一面镜子，我已经把能照出的东西都给你了。"
        "如果继续在这里分析，可能只是情绪的重复。现在，真正能改变这段关系的，"
        "是你把刚才那个问题问出口。"
    )


def test_session_state_defaults_are_independent():
    first, second = SessionState(), SessionState()
    first.fingerprints.append(fingerprint("abc"))
    assert second.fingerprints == []

import pytest

from mirror_api.fact_filter import (
    assign_evidence_ids,
    clean_fact_texts,
    contains_inference,
)
from mirror_api.lexicon import INFERENCE_TERMS


def test_filter_drops_judgement_facts():
    assert clean_fact_texts(["他很生气", "他在乎你", "他情绪失控"]) == []


def test_filter_keeps_observable_fact():
    assert clean_fact_texts(["对方摔门后离开房间"]) == ["对方摔门后离开房间"]


def test_filter_dedupes_and_strips():
    assert clean_fact_texts([" 对方离开房间 ", "对方离开房间", ""]) == ["对方离开房间"]


def test_assign_ids_are_continuous():
    facts = assign_evidence_ids(["a", "b", "c"])
    assert [f.id for f in facts] == ["E-001", "E-002", "E-003"]


def test_assign_ids_keep_fact_text():
    facts = assign_evidence_ids(["我发了三条消息", "对方没有回复"])

    assert [(f.id, f.fact) for f in facts] == [
        ("E-001", "我发了三条消息"),
        ("E-002", "对方没有回复"),
    ]


def test_assign_ids_past_ten_are_unpadded_continuation():
    facts = assign_evidence_ids([f"事实{index}" for index in range(12)])

    assert [f.id for f in facts] == [f"E-{index:03d}" for index in range(1, 13)]


def test_assign_ids_on_empty_input_is_empty():
    assert assign_evidence_ids([]) == []


def test_ids_have_no_gaps_or_duplicates():
    facts = assign_evidence_ids(["a", "b", "c", "d"])

    ids = [f.id for f in facts]
    assert len(ids) == len(set(ids))
    assert ids == [f"E-{index:03d}" for index in range(1, len(ids) + 1)]


def test_ids_stay_continuous_after_filtering():
    facts = assign_evidence_ids(clean_fact_texts(["a", "他很生气", "  a ", "b"]))
    assert [(f.id, f.fact) for f in facts] == [("E-001", "a"), ("E-002", "b")]


def test_assign_ids_documents_cleaning_precondition():
    # assign_evidence_ids is a pure ID assigner: cleaning must happen first, so
    # the precondition has to be visible to callers in the docstring.
    assert "clean_fact_texts" in (assign_evidence_ids.__doc__ or "")


def test_contains_inference_is_true_for_lexicon_term():
    assert contains_inference("他故意不理我") is True


def test_contains_inference_is_false_for_observable_text():
    assert contains_inference("对方摔门后离开房间") is False


def test_contains_inference_accepts_empty_text():
    assert contains_inference("") is False


@pytest.mark.parametrize("term", INFERENCE_TERMS)
def test_every_lexicon_term_is_inference(term):
    assert contains_inference(f"他{term}我") is True


def test_controller_ruling_terms_are_in_lexicon():
    # R1 (在乎) and R2 (测试) are controller rulings this filter depends on; a
    # lexicon regression would silently weaken every test above.
    assert {"在乎", "测试"} <= set(INFERENCE_TERMS)


def test_dedupe_preserves_first_occurrence_order():
    assert clean_fact_texts(["b", "a", "b", "a"]) == ["b", "a"]


def test_clean_on_empty_input_is_empty():
    assert clean_fact_texts([]) == []


def test_clean_drops_whitespace_only_entries():
    assert clean_fact_texts(["   ", "\n\t ", "对方没有回复"]) == ["对方没有回复"]


def test_clean_is_idempotent():
    once = clean_fact_texts([" 对方离开房间 ", "他很生气", "对方离开房间"])

    assert clean_fact_texts(once) == once

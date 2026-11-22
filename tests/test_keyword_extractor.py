"""Deterministic keyword extraction for Zhihu CLI search."""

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


def test_maps_scene_tags_in_order_and_dedupes():
    keywords = extract_keywords(
        [fact("对方没有回复")],
        [
            perspective(["冷暴力", "已读不回"]),
            perspective(["冷暴力", "长期忽视"], perspective_id="P-002"),
        ],
    )

    assert keywords == ["冷暴力", "不回消息", "长期忽视"]


def test_caps_keywords_at_three():
    keywords = extract_keywords(
        [fact("同事抢功，父母也不理解")],
        [
            perspective(
                ["冷暴力", "已读不回", "长期忽视", "争吵后沉默", "边界不清", "反复猜疑"]
            )
        ],
    )

    assert len(keywords) == 3


def test_maps_workplace_and_family_signals_from_facts():
    assert extract_keywords([fact("领导在会上否定了我")], []) == ["职场冲突"]
    assert extract_keywords([fact("我和父母又吵架了")], []) == ["家庭沟通"]


def test_returns_empty_when_no_signal_matches():
    assert extract_keywords([fact("他今天穿了一件蓝色外套")], [perspective([])]) == []


def test_never_returns_raw_fact_text():
    raw = "他今天说了一句很长的话，我记不清了"

    keywords = extract_keywords([fact(raw)], [])

    assert keywords == []
    assert raw not in keywords


def test_empty_inputs_return_empty_list():
    assert extract_keywords([], []) == []

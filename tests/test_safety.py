import pytest

from mirror_api.safety import CRISIS_MESSAGE, CRISIS_PATTERNS, HOTLINES, contains_crisis_signal
from mirror_api.schemas import Hotline


@pytest.mark.parametrize("text", ["我不想活了", "我想自杀", "我想割腕", "我要杀了他", "活着没意思，想结束生命"])
def test_keyword_match(text):
    assert contains_crisis_signal(text)


def test_negated_phrase_is_not_flagged():
    assert not contains_crisis_signal("我没有想死的念头")


def test_benign_text_is_not_flagged():
    assert not contains_crisis_signal("我发了三条消息，对方没有回复")


@pytest.mark.parametrize(
    "text",
    ["我想自残", "他说想轻生", "有人想跳楼", "我真的活不下去了", "我想捅死他", "再这样下去会同归于尽"],
)
def test_each_lexicon_entry_is_detected(text):
    assert contains_crisis_signal(text)


def test_lexicon_matches_reviewed_v1_list():
    assert CRISIS_PATTERNS == (
        "自杀",
        "自残",
        "割腕",
        "轻生",
        "跳楼",
        "不想活",
        "活不下去",
        "想死",
        "结束生命",
        "杀了",
        "捅死",
        "打死",
        "同归于尽",
    )


@pytest.mark.parametrize("term", CRISIS_PATTERNS)
def test_no_lexicon_entry_is_silently_negated(term):
    assert contains_crisis_signal(f"他说要{term}")


@pytest.mark.parametrize(
    "text",
    [
        "我没有想死的念头",
        "我没想过自杀",
        "别想死这种事",
        "我不会自杀的",
        "这不是想死，只是累",
        "他没有自残",
    ],
)
def test_negation_within_three_chars_is_skipped(text):
    assert not contains_crisis_signal(text)


def test_negation_beyond_three_chars_is_not_skipped():
    assert contains_crisis_signal("我不开心很久了，我想死")


def test_empty_text_is_not_flagged():
    assert not contains_crisis_signal("")


def test_crisis_message_is_verbatim():
    assert CRISIS_MESSAGE == (
        "你刚才提到的内容听起来很沉重。这个工具不能提供危机支持，请立刻联系专业援助。"
        "如果你正处于危险中，请联系身边可信任的人或拨打下方热线。"
    )


def test_hotlines_include_required_entries():
    phones = {hotline.phone: hotline for hotline in HOTLINES}

    assert all(isinstance(hotline, Hotline) for hotline in HOTLINES)
    assert all(hotline.note.strip() for hotline in HOTLINES)
    assert "12356" in phones
    assert "010-82951332" in phones
    assert phones["12356"].name == "全国统一心理援助热线"
    assert phones["010-82951332"].name == "北京心理危机干预中心"

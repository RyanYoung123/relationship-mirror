"""Fixed lexicons for deterministic intake validation.

The inference lexicon is a reviewed v1 list. It is shared with the fact filter
and the acceptance fixtures, so entries are added deliberately and pinned by
tests rather than tuned ad hoc.
"""

INFERENCE_TERMS: tuple[str, ...] = (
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
)

EMPTY_FACTS_MESSAGE = "请至少描述一个对方的具体行为或语言，否则分析将没有依据。"

"""Opt-in live recall checks for the three core keyword scenarios.

These calls use the real Zhihu CLI and consume quota. They are skipped unless
``ZHIHU_CLI_LIVE=1`` is set explicitly.
"""

import os
import shutil

import pytest

from mirror_api.anchor_index import sanitize_results
from mirror_api.zhihu_cli import ZhihuCLIClient

LIVE = os.environ.get("ZHIHU_CLI_LIVE") == "1"

pytestmark = pytest.mark.skipif(
    not LIVE,
    reason="set ZHIHU_CLI_LIVE=1 to run real CLI recall checks (consumes quota)",
)

SCENARIOS = (
    ("伴侣不回消息", "男朋友 不回消息"),
    ("同事抢功", "同事 抢功"),
    ("父母贬低", "父母 贬低"),
)


def test_three_scenarios_return_at_least_one_answer():
    executable = os.environ.get("ZHIHU_CLI_COMMAND", "").strip()
    if not executable and shutil.which("zhihu-cli") is None:
        pytest.skip("zhihu-cli is not available on PATH and ZHIHU_CLI_COMMAND is empty")

    client = ZhihuCLIClient(executable=executable or None, count=5)

    for scenario, keyword in SCENARIOS:
        raw = client.search(keyword, count=5)
        indexes = sanitize_results(raw)

        assert indexes, f"{scenario} ({keyword}) returned no valid Answer"
        for index in indexes:
            assert index.author_name
            assert index.question_title
            assert index.answer_url

"""Opt-in live recall checks for the four core conflict scenarios.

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
    ("伴侣不回消息", "男朋友 不回消息", "no_reply"),
    ("同事抢功", "同事 抢功", "work_credit"),
    ("父母贬低", "父母 贬低", "belittle"),
    ("朋友借钱不还", "朋友 借钱不还", "debt"),
)


def test_all_scenarios_return_at_least_one_answer():
    executable = os.environ.get("ZHIHU_CLI_COMMAND", "").strip()
    if not executable and shutil.which("zhihu-cli") is None:
        pytest.skip("zhihu-cli is not available on PATH and ZHIHU_CLI_COMMAND is empty")

    client = ZhihuCLIClient(executable=executable or None, count=5)
    records: list[dict[str, object]] = []

    for scenario, keyword, conflict in SCENARIOS:
        raw = client.search(keyword, count=5)
        indexes = sanitize_results(raw)
        status = "matched" if indexes else "no_match"
        records.append(
            {
                "scenario": scenario,
                "conflict_domain": conflict,
                "query": keyword,
                "candidate_count": len(indexes),
                "status": status,
            }
        )
        print(
            "anchor_recall "
            f"scenario={scenario} "
            f"conflict_domain={conflict} "
            f"query={keyword} "
            f"candidate_count={len(indexes)} "
            f"status={status}",
            flush=True,
        )

        assert indexes, f"{scenario} ({keyword}) returned no valid Answer"
        for index in indexes:
            assert index.author_name
            assert index.question_title
            assert index.answer_url

    assert [record["conflict_domain"] for record in records] == [
        "no_reply",
        "work_credit",
        "belittle",
        "debt",
    ]

"""Manual fact-purity check.

Runs one real analysis against the configured model and prints only the final
fact list (never the raw input). Intended for a human to scan for motive,
personality, intent, or emotional-state words.

Usage: uv run python scripts/manual_fact_check.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mirror_api.anchors import AnchorRepository
from mirror_api.config import Settings
from mirror_api.llm import OpenAICompatibleClient
from mirror_api.pipeline import run_analysis

FIXTURE = ROOT / "tests" / "fixtures" / "inference_heavy.json"


def main() -> None:
    settings = Settings()
    sentences = json.loads(FIXTURE.read_text(encoding="utf-8"))

    result = run_analysis(
        facts_text="\n".join(sentences),
        thoughts_text="",
        llm=OpenAICompatibleClient(settings),
        anchors=AnchorRepository.from_file(settings.anchor_data_path),
        analysis_id="an_manual_check",
    )

    print(
        json.dumps(
            [fact.model_dump() for fact in result.facts],
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

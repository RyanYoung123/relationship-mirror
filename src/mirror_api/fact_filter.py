"""Fact purity filter and evidence IDs for model output and intake.

The intake stage asks the user to rewrite inference language, but the analysis
model can still return judgements such as "他很生气" in its ``facts`` list. This
module is the server-side last line of defence: anything carrying an inference
term is dropped before facts are rendered or cited, and surviving facts get
stable ``E-001`` style IDs so perspectives can cite them.
"""

from collections.abc import Sequence

from mirror_api.lexicon import INFERENCE_TERMS
from mirror_api.schemas import Fact

__all__ = ["assign_evidence_ids", "clean_fact_texts", "contains_inference"]

EVIDENCE_ID_PREFIX = "E"


def contains_inference(text: str) -> bool:
    """Return True when ``text`` contains any reviewed inference term."""
    return any(term in text for term in INFERENCE_TERMS)


def clean_fact_texts(texts: Sequence[str]) -> list[str]:
    """Strip, drop blanks, drop inference, and de-duplicate in input order."""
    cleaned: list[str] = []
    seen: set[str] = set()

    for raw in texts:
        text = raw.strip()
        if not text or text in seen or contains_inference(text):
            continue
        seen.add(text)
        cleaned.append(text)

    return cleaned


def assign_evidence_ids(texts: Sequence[str]) -> list[Fact]:
    """Wrap texts as facts with continuous IDs ``E-001``, ``E-002``, ...

    ``texts`` must already be cleaned via :func:`clean_fact_texts`; this is a
    pure ID assigner and assigns one ID per entry as given, so blanks,
    duplicates or inference facts passed through would still receive IDs.
    """
    return [
        Fact(id=f"{EVIDENCE_ID_PREFIX}-{index:03d}", fact=text)
        for index, text in enumerate(texts, start=1)
    ]

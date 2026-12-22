"""An ordered list of models to try, so one model's failure never stops grading.

The fallbacks an administrator saved come first, then ``STTIHUB_AI_FALLBACK_MODELS``
(a comma-separated list). ``model_chain`` puts the standard model first, then the fallbacks, dropping blanks and repeats.
``usable_models`` removes names the provider no longer lists, keeping the order,
and reports what it dropped so an administrator can be warned.
"""

import os
from typing import Iterable, Optional


def model_chain(primary: str, fallbacks_csv: Optional[str] = None) -> list[str]:
    from src.services.ai.llm.model_settings import active_settings

    raw = fallbacks_csv if fallbacks_csv is not None else os.environ.get("STTIHUB_AI_FALLBACK_MODELS", "")
    saved = list(active_settings().fallback_models) if fallbacks_csv is None else []
    chain: list[str] = []
    for name in [primary, *saved, *raw.split(",")]:
        name = name.strip()
        if name and name not in chain:
            chain.append(name)
    return chain


def usable_models(chain: Iterable[str], available: set[str]) -> tuple[list[str], list[str]]:
    """(models still listed by the provider, in order; models dropped)."""
    kept, dropped = [], []
    for name in chain:
        (kept if name in available else dropped).append(name)
    return kept, dropped

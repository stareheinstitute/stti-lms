"""Makes a value safe to keep in the audit log: no secrets, bounded size, JSON only.

A key whose name suggests a credential keeps its place but loses its value, so
the log still shows that a password or token changed without holding it.
"""

import re
from datetime import date, datetime
from typing import Any

REMOVED = "[removed]"
MAX_TEXT_CHARACTERS = 1000
MAX_ITEMS = 50
MAX_DEPTH = 6

_SECRET_KEY = re.compile(
    r"pass(word|wd|phrase)|secret|token|api[_-]?key|authorization|credential|private[_-]?key|cookie|(^|[_-])otp($|[_-])|recovery|jwt|bearer",
    re.IGNORECASE,
)


def is_secret_key(key: Any) -> bool:
    return bool(_SECRET_KEY.search(str(key)))


def scrub(value: Any, _depth: int = 0) -> Any:
    """``value`` as plain JSON data with every secret field's value replaced."""
    if _depth >= MAX_DEPTH:
        return "[too deep]"
    if isinstance(value, dict):
        return {
            str(k)[:80]: REMOVED if is_secret_key(k) else scrub(v, _depth + 1)
            for k, v in list(value.items())[:MAX_ITEMS]
        }
    if isinstance(value, (list, tuple, set)):
        return [scrub(v, _depth + 1) for v in list(value)[:MAX_ITEMS]]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    text = value.value if hasattr(value, "value") and isinstance(getattr(value, "value"), (str, int)) else str(value)
    return text if not isinstance(text, str) or len(text) <= MAX_TEXT_CHARACTERS else text[:MAX_TEXT_CHARACTERS] + "…"

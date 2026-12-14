"""Removes personal data and secrets from text before it is sent to an AI model.

``redact(text, known_names)`` is pure. It replaces, with bracketed labels:

- email addresses, phone numbers and student or file numbers written as
  ``ID``/``Student No``/``Reg`` followed by digits;
- well-known key formats (OpenAI-style ``sk-``, GitHub ``ghp_``/``github_pat_``,
  AWS ``AKIA``, Google ``AIza``, Slack ``xox``, JWTs, private key blocks) and
  ``key = value`` assignments whose name looks secret;
- the given names, only where they stand as whole words, so a student called
  "Grace" loses "Grace" but not "graceful", and "Will" is not removed from
  "willing".

Names of one or two letters are ignored: they would damage ordinary text.
"""

import re
from typing import Iterable

MIN_NAME_LENGTH = 3

_PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)
_KEY_FORMATS = re.compile(
    r"\b(?:sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{30,}|xox[abprs]-[A-Za-z0-9\-]{10,}"
    r"|eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,})\b"
)
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b([A-Za-z0-9_]*(?:secret|token|passw(?:or)?d|api[_-]?key|private[_-]?key|access[_-]?key)[A-Za-z0-9_]*)"
    r"(\s*[:=]\s*)(['\"]?)([^\s'\"]{4,})\3"
)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<![\w.])\+?\d[\d\s().\-]{7,}\d(?![\w])")
_FILE_NUMBER = re.compile(r"(?i)\b(?:student|reg(?:istration)?|admission|id)\s*(?:no\.?|number|#)?\s*[:#]?\s*[A-Z]{0,4}[/\-]?\d{3,}[\w/\-]*")


def _names_pattern(names: Iterable[str]):
    parts: set[str] = set()
    for name in names:
        for word in re.split(r"\s+", (name or "").strip()):
            if len(word) >= MIN_NAME_LENGTH:
                parts.add(re.escape(word))
    if not parts:
        return None
    ordered = sorted(parts, key=len, reverse=True)
    return re.compile(r"(?<![\w])(?:" + "|".join(ordered) + r")(?![\w])", re.IGNORECASE)


def redact(text: str, known_names: Iterable[str] = ()) -> str:
    """``text`` with secrets, contact details, file numbers and ``known_names`` removed."""
    text = _PRIVATE_KEY.sub("[REDACTED KEY]", text)
    text = _KEY_FORMATS.sub("[REDACTED KEY]", text)
    text = _SECRET_ASSIGNMENT.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)
    text = _EMAIL.sub("[EMAIL]", text)
    text = _FILE_NUMBER.sub("[ID]", text)
    text = _PHONE.sub("[PHONE]", text)
    names = _names_pattern(known_names)
    return names.sub("[NAME]", text) if names else text

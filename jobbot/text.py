"""Small text helpers (HTML to text, tokenising)."""
from __future__ import annotations

import html
import re

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    # Greenhouse returns HTML that is itself HTML-escaped
    text = html.unescape(html.unescape(raw))
    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", text, flags=re.I)
    text = _TAG.sub(" ", text)
    return _WS.sub(" ", text).strip()


def normalise(text: str) -> str:
    return _WS.sub(" ", text.lower()).strip()


def contains_term(text: str, term: str) -> bool:
    """Whole-word / whole-phrase match, case-insensitive. Handles terms like 'C#', 'Power BI'."""
    t = re.escape(term.lower())
    # Single letters like "R" need stricter edges so "R&D" or "C-suite" don't count
    edge = r"a-z0-9&\-'’/" if len(term) == 1 else r"a-z0-9"
    return re.search(rf"(?<![{edge}]){t}(?![{edge}])", text.lower()) is not None

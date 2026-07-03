"""Word/line diffing for the review surface (Feature 003 FR-202)."""

from __future__ import annotations

import difflib


def text_diff(before: str, after: str) -> str:
    """Return a compact unified diff of two texts (empty string if identical)."""
    if before == after:
        return ""
    lines = difflib.unified_diff(
        before.splitlines(),
        after.splitlines(),
        fromfile="before",
        tofile="after",
        lineterm="",
        n=2,
    )
    return "\n".join(lines)

"""Tamper-evident content hashing for approvals (Feature 003 FR-221)."""

from __future__ import annotations

import hashlib
import json


def content_hash(payload: dict) -> str:
    """Deterministic sha256 of a JSON-able payload (stable key order)."""
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

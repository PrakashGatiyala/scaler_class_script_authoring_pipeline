"""CLI: dump the captured review signal as JSONL (Decision Q13).

Usage:
    python -m app.cli.export preferences   # DPO/RFT pairs {chosen, rejected, context}
    python -m app.cli.export edits         # full edit tuples + context
    python -m app.cli.export approved       # approved scripts as exemplars

Reads from the configured database (backend/.env DATABASE_URL). Prints one JSON object per line.
"""

from __future__ import annotations

import json
import sys

from sqlmodel import Session

from app.db import engine, init_db
from app.services import review_service

_EXPORTERS = {
    "preferences": review_service.export_preferences,
    "edits": review_service.export_edits,
    "approved": review_service.export_approved,
}


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    kind = argv[0] if argv else "edits"
    if kind not in _EXPORTERS:
        print(f"unknown export '{kind}'; choose one of {sorted(_EXPORTERS)}", file=sys.stderr)
        return 2

    init_db()
    with Session(engine) as session:
        rows = _EXPORTERS[kind](session)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Feature 003 tests: versioning, regeneration, locks, sign-off, exports (fake LLM)."""

from __future__ import annotations

import json


def _brief_payload(**over) -> dict:
    base = dict(
        topic="Indexing in PostgreSQL",
        agenda=[{"id": f"a{i}", "title": f"Topic {i}"} for i in range(3)],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=90,
        content_pct=60,
        code_pct=40,
        instructor_name="Ada",
    )
    base.update(over)
    return base


def _generate(client) -> dict:
    brief_id = client.post("/api/briefs", json=_brief_payload()).json()["brief"]["id"]
    resp = client.post(f"/api/briefs/{brief_id}/generate", json={})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _agenda(script: dict) -> list[dict]:
    return [s for s in script["segments"] if s["role"] == "agenda"]


def _get(client, script_id: str) -> dict:
    return client.get(f"/api/scripts/{script_id}").json()


def test_edit_creates_new_version_leaves_others(client):  # AC-201
    script = _generate(client)
    target, other = _agenda(script)[0], _agenda(script)[1]

    resp = client.patch(
        f"/api/scripts/{script['id']}/segments/{target['id']}",
        json={"instructor_name": "Ada", "body": "EDITED BODY", "reason": "tone"},
    )
    assert resp.status_code == 200, resp.text
    new = resp.json()
    assert new["version"] == 2 and new["body"] == "EDITED BODY"

    after = {s["agenda_item_id"]: s for s in _agenda(_get(client, script["id"]))}
    assert after[target["agenda_item_id"]]["version"] == 2
    assert after[other["agenda_item_id"]]["version"] == 1  # untouched

    diff = client.get(f"/api/scripts/{script['id']}/segments/{new['id']}/diff").json()
    assert diff["source"] == "manual_edit"
    assert "EDITED BODY" in diff["after"]


def test_invalid_reason_rejected(client):
    script = _generate(client)
    seg = _agenda(script)[0]
    resp = client.patch(
        f"/api/scripts/{script['id']}/segments/{seg['id']}",
        json={"instructor_name": "Ada", "body": "x", "reason": "not-a-reason"},
    )
    assert resp.status_code == 422


def test_regenerate_candidate_then_accept(client):  # AC-202
    script = _generate(client)
    target = _agenda(script)[0]
    total_before = sum(s["allocated_min"] for s in script["segments"])

    cand = client.post(
        f"/api/scripts/{script['id']}/segments/{target['id']}/regenerate",
        json={"instructor_name": "Ada", "instruction": "make it more advanced"},
    ).json()
    assert cand["status"] == "candidate"

    # Candidate is not current yet.
    mid = {s["agenda_item_id"]: s for s in _agenda(_get(client, script["id"]))}
    assert mid[target["agenda_item_id"]]["version"] == 1

    accepted = client.post(
        f"/api/scripts/{script['id']}/segments/{cand['id']}/accept", json={}
    )
    assert accepted.status_code == 200

    after = _get(client, script["id"])
    tgt = next(s for s in _agenda(after) if s["agenda_item_id"] == target["agenda_item_id"])
    assert tgt["version"] == 2
    assert sum(s["allocated_min"] for s in after["segments"]) == total_before  # totals intact

    diff = client.get(f"/api/scripts/{script['id']}/segments/{cand['id']}/diff").json()
    assert "instruction" not in diff or diff["source"].startswith("regeneration")


def test_reject_leaves_prior_current(client):  # FR-212
    script = _generate(client)
    target = _agenda(script)[0]
    cand = client.post(
        f"/api/scripts/{script['id']}/segments/{target['id']}/regenerate",
        json={"instructor_name": "Ada"},
    ).json()
    client.post(f"/api/scripts/{script['id']}/segments/{cand['id']}/reject", json={})
    after = _get(client, script["id"])
    tgt = next(s for s in _agenda(after) if s["agenda_item_id"] == target["agenda_item_id"])
    assert tgt["version"] == 1


def test_locked_segment_survives_bulk_regenerate(client):  # AC-206 / AC-207
    script = _generate(client)
    a0, a1 = _agenda(script)[0], _agenda(script)[1]
    total_before = sum(s["allocated_min"] for s in script["segments"])

    client.post(f"/api/scripts/{script['id']}/segments/{a0['id']}/lock", json={"locked": True})
    resp = client.post(
        f"/api/scripts/{script['id']}/regenerate-all", json={"instructor_name": "Ada"}
    )
    assert resp.status_code == 200
    after = resp.json()
    by_item = {s["agenda_item_id"]: s for s in _agenda(after)}
    assert by_item[a0["agenda_item_id"]]["version"] == 1  # locked, untouched
    assert by_item[a1["agenda_item_id"]]["version"] == 2  # regenerated
    assert sum(s["allocated_min"] for s in after["segments"]) == total_before  # totals intact


def test_approve_blocked_by_changes_requested(client):  # AC-204
    script = _generate(client)
    a0 = _agenda(script)[0]
    client.post(
        f"/api/scripts/{script['id']}/segments/{a0['id']}/request-changes",
        json={"instructor_name": "Ada"},
    )
    blocked = client.post(
        f"/api/scripts/{script['id']}/approve", json={"instructor_name": "Ada"}
    )
    assert blocked.status_code == 409

    client.patch(
        f"/api/scripts/{script['id']}/segments/{a0['id']}",
        json={"instructor_name": "Ada", "body": "addressed the feedback"},
    )
    ok = client.post(f"/api/scripts/{script['id']}/approve", json={"instructor_name": "Ada"})
    assert ok.status_code == 200


def test_approve_writes_hash_and_freezes(client):  # AC-203
    script = _generate(client)
    resp = client.post(
        f"/api/scripts/{script['id']}/approve",
        json={"instructor_name": "Ada", "comment": "LGTM"},
    )
    assert resp.status_code == 200
    approval = resp.json()
    assert approval["content_hash"]
    assert approval["approved_version"] == 1

    assert _get(client, script["id"])["status"] == "approved"

    a0 = _agenda(script)[0]
    frozen = client.patch(
        f"/api/scripts/{script['id']}/segments/{a0['id']}",
        json={"instructor_name": "Ada", "body": "should be blocked"},
    )
    assert frozen.status_code == 409


def test_preferences_export_has_pairs(client):  # AC-205
    script = _generate(client)
    a0, a1 = _agenda(script)[0], _agenda(script)[1]
    client.patch(
        f"/api/scripts/{script['id']}/segments/{a0['id']}",
        json={"instructor_name": "Ada", "body": "MANUAL EDIT"},
    )
    cand = client.post(
        f"/api/scripts/{script['id']}/segments/{a1['id']}/regenerate",
        json={"instructor_name": "Ada"},
    ).json()
    client.post(f"/api/scripts/{script['id']}/segments/{cand['id']}/accept", json={})

    resp = client.get("/api/exports/preferences")
    assert resp.status_code == 200
    rows = [json.loads(line) for line in resp.text.splitlines() if line.strip()]
    assert len(rows) >= 2
    for row in rows:
        assert "chosen" in row and "rejected" in row
        assert row["context"]["model"] is not None
        assert row["context"]["plan_slot"] is not None

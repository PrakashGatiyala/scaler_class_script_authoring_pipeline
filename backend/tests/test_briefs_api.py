"""Feature 001 API tests for the briefs endpoints."""

from __future__ import annotations


def _payload(**overrides) -> dict:
    base = dict(
        topic="Indexing in PostgreSQL",
        agenda=[
            {"id": "a0", "title": "B-Tree basics"},
            {"id": "a1", "title": "Query planner"},
        ],
        beginner_pct=70,
        advanced_pct=30,
        duration_min=90,
        content_pct=60,
        code_pct=40,
        instructor_name="Ada L.",
    )
    base.update(overrides)
    return base


def test_create_valid_brief_returns_201_with_report(client):
    resp = client.post("/api/briefs", json=_payload())
    assert resp.status_code == 201
    body = resp.json()
    assert body["brief"]["id"]
    assert body["report"]["ok"] is True
    assert body["report"]["computed"]["feasible"] is True


def test_create_brief_empty_agenda_returns_422_with_report(client):  # AC-001
    resp = client.post("/api/briefs", json=_payload(agenda=[]))
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["ok"] is False
    assert any("agenda" in e.lower() for e in detail["errors"])


def test_create_brief_bad_split_returns_422(client):  # AC-002 (Decision Q6)
    resp = client.post("/api/briefs", json=_payload(beginner_pct=60, advanced_pct=30))
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert any("beginner_pct + advanced_pct" in e for e in detail["errors"])


def test_create_infeasible_brief_returns_201_with_tension(client):  # AC-003
    agenda = [{"id": f"a{i}", "title": f"Topic {i}"} for i in range(10)]
    resp = client.post("/api/briefs", json=_payload(agenda=agenda, duration_min=30))
    assert resp.status_code == 201
    report = resp.json()["report"]
    assert report["computed"]["feasible"] is False
    assert any(t["id"] == "duration_vs_agenda" for t in report["tensions"])


def test_get_brief_roundtrip(client):
    created = client.post("/api/briefs", json=_payload()).json()["brief"]
    resp = client.get(f"/api/briefs/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["topic"] == "Indexing in PostgreSQL"
    assert resp.json()["instructor_name"] == "Ada L."


def test_get_missing_brief_returns_404(client):
    assert client.get("/api/briefs/does-not-exist").status_code == 404

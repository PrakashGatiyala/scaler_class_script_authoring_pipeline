"""Feature 002 API tests: generation, tension guard, retrieval (fake LLM via fixture)."""

from __future__ import annotations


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


def _create_brief(client, **over) -> str:
    resp = client.post("/api/briefs", json=_brief_payload(**over))
    assert resp.status_code == 201, resp.text
    return resp.json()["brief"]["id"]


def test_generate_feasible_brief_returns_script(client):
    brief_id = _create_brief(client)
    resp = client.post(f"/api/briefs/{brief_id}/generate", json={})
    assert resp.status_code == 200, resp.text
    script = resp.json()
    assert script["id"]
    assert any(s["role"] == "opening" for s in script["segments"])
    assert any(s["role"] == "closing" for s in script["segments"])
    assert sum(1 for s in script["segments"] if s["role"] == "agenda") == 3
    assert script["structural_report"]["all_pass"] is True


def test_generate_blocks_on_unresolved_tensions(client):  # FR-034
    agenda = [{"id": f"a{i}", "title": f"T{i}"} for i in range(10)]
    brief_id = _create_brief(client, agenda=agenda, duration_min=30)
    resp = client.post(f"/api/briefs/{brief_id}/generate", json={})
    assert resp.status_code == 409
    assert resp.json()["detail"]["reason"] == "unresolved_tensions"


def test_generate_proceeds_with_acknowledge(client):  # FR-034
    agenda = [{"id": f"a{i}", "title": f"T{i}"} for i in range(10)]
    brief_id = _create_brief(client, agenda=agenda, duration_min=30)
    resp = client.post(f"/api/briefs/{brief_id}/generate", json={"acknowledge": True})
    assert resp.status_code == 200, resp.text
    assert sum(1 for s in resp.json()["segments"] if s["role"] == "agenda") == 10


def test_generate_with_directive(client):
    agenda = [{"id": f"a{i}", "title": f"T{i}"} for i in range(10)]
    brief_id = _create_brief(client, agenda=agenda, duration_min=30)
    resp = client.post(
        f"/api/briefs/{brief_id}/generate",
        json={"directives": [{"extend_duration_to": 80}]},
    )
    assert resp.status_code == 200, resp.text
    total = sum(s["allocated_min"] for s in resp.json()["segments"])
    assert total == 80


def test_get_script_roundtrip(client):
    brief_id = _create_brief(client)
    script_id = client.post(f"/api/briefs/{brief_id}/generate", json={}).json()["id"]
    resp = client.get(f"/api/scripts/{script_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == script_id


def test_generate_missing_brief_404(client):
    assert client.post("/api/briefs/nope/generate", json={}).status_code == 404

"""Pytest fixtures: in-memory DB TestClient, and a fake LLM (no network)."""

from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

import app.models.brief  # noqa: F401  register tables on the metadata
import app.models.review  # noqa: F401
import app.models.script  # noqa: F401
from app.api.scripts import get_llm_dep
from app.db import get_session
from app.evals.rubric import DIMENSIONS
from app.main import app


class FakeLLM:
    """Deterministic stand-in for the LLM. Classifies the prompt and returns canned JSON.

    Records every call in ``self.calls`` so tests can assert e.g. that the self-refine pass ran.
    """

    def __init__(self) -> None:
        self.calls: list[dict] = []

    @staticmethod
    def _kind(system: str) -> str:
        if "list the key concepts" in system:
            return "concepts"
        if "opening a live class" in system:
            return "opening"
        if "closing a live class" in system:
            return "closing"
        if "teaching editor" in system:
            return "refine"
        if "strict grader" in system:
            return "judge"
        if "compare two class scripts" in system:
            return "pairwise"
        if "single pass" in system.lower():
            return "whole_script"
        return "segment"

    def complete(self, *, system, messages, model, temperature, max_tokens=4096) -> str:
        user = messages[-1]["content"] if messages else ""
        kind = self._kind(system)
        self.calls.append({"kind": kind, "system": system, "user": user})

        if kind == "concepts":
            ids = re.findall(r"id=(\w+)", user)
            return json.dumps({"concepts": {i: [f"{i}-concept"] for i in ids}})
        if kind == "opening":
            return json.dumps({"opening": "Welcome! Today we make sense of the topic."})
        if kind == "closing":
            return json.dumps({"closing": "Recap of what we covered; next time we go deeper."})
        if kind == "judge":
            return json.dumps(
                {
                    "scores": {d: 4.5 for d in DIMENSIONS},
                    "justifications": {d: "meets the bar" for d in DIMENSIONS},
                }
            )
        if kind == "pairwise":
            head = user.split("Script B:")[0]
            return json.dumps({"winner": "A" if "GOLDEN" in head else "B"})
        if kind == "whole_script":
            items = re.findall(r"index=(\d+): (.+?) \[(\w+),", user)
            segments = []
            for idx, title, k in items:
                cbs = (
                    [{"language": "sql", "code": "SELECT 1;", "walkthrough": ["run"]}]
                    if k in ("code", "mixed")
                    else []
                )
                segments.append(
                    {
                        "index": int(idx),
                        "body": f"We teach {title} with a worked example.",
                        "code_blocks": cbs,
                        "checkpoints": [
                            {"kind": "question", "prompt": "What did we do?", "answer": "x"}
                        ],
                        "transition_out": "Next.",
                        "rationale": "Calibrated to the audience.",
                    }
                )
            return json.dumps(
                {"opening": "Hook + framing.", "closing": "Recap + next.", "segments": segments}
            )

        prefix = "Refined: " if kind == "refine" else ""
        return json.dumps(
            {
                "body": prefix + "We explain the idea and walk through a worked example.",
                "code_blocks": [
                    {"language": "sql", "code": "SELECT 1;", "walkthrough": ["run it"]}
                ],
                "checkpoints": [
                    {"kind": "question", "prompt": "What did we just do?", "answer": "explained it"}
                ],
                "transition_out": "With that in place, let's move on.",
                "rationale": "Depth and example calibrated to the audience split.",
            }
        )


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def _get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = _get_session
    app.dependency_overrides[get_llm_dep] = lambda: FakeLLM()
    # No `with` block -> lifespan (and real-DB init) is skipped; the override supplies the DB.
    yield TestClient(app)
    app.dependency_overrides.clear()

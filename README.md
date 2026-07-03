# Class Script Authoring Pipeline

Turn a short, structured **instructor brief** into a **teaching-ready class script** — one an
instructor can read, lightly edit, and approve, rather than write from scratch.

- **Backend:** Python + FastAPI + Pydantic v2 + SQLModel (SQLite)
- **Frontend:** React + Vite + TypeScript + TanStack Query
- **Model:** Anthropic Claude (behind a provider-agnostic client; an offline stub is included so the
  whole app runs without credits)

The core idea is **plan-then-write**: a deterministic planner fixes per-segment minutes, the
content/code ratio, and concept ordering _before_ the model writes any prose — so faithfulness to
the brief (coverage, timing, ratio, level) is a **structural property, not a hope**. Every draft
carries a faithfulness self-check, the human reviews/edits/approves, and an evaluation harness turns
quality into a single **go/no-go** verdict.

---

## Contents

- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Add your Claude API key](#add-your-claude-api-key) ← **read this**
- [Run the app](#run-the-app)
- [Run modes (real / fast / offline)](#run-modes)
- [Configuration (environment variables)](#configuration)
- [Using the app](#using-the-app)
- [Tests](#tests)
- [Evaluation harness](#evaluation-harness)
- [Sample outputs](#sample-outputs)
- [Project structure](#project-structure)
- [How it maps to the assignment](#how-it-maps-to-the-assignment)
- [Notes & limitations](#notes--limitations)

---

## Requirements

- **Python 3.10+**
- **Node.js 18+** and npm
- An **Anthropic API key** with a little credit (or run fully offline — see [Run modes](#run-modes))

---

## Quick start

```bash
# 1) Backend: create a virtualenv and install
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 2) Add your Claude API key (see the next section)
cp .env.example .env
#   then edit .env and paste your key into ANTHROPIC_API_KEY=

# 3) Start the backend (from backend/, venv active)
uvicorn app.main:app --port 8000

# 4) Frontend (in a second terminal)
cd frontend
npm install
npm run dev            # serves http://localhost:5173
```

Then open **http://localhost:5173**.

---

## Add your Claude API key

The backend reads the key from `backend/.env`, which is **gitignored** (it is never committed).

1. Copy the template:
   ```bash
   cd backend
   cp .env.example .env
   ```
2. Open `backend/.env` and paste your key:
   ```dotenv
   ANTHROPIC_API_KEY=sk-ant-...your-key...
   ```
3. (Optional) Pick the models your account has access to. Defaults are Sonnet-class:
   ```dotenv
   GENERATION_MODEL=claude-sonnet-4-5
   JUDGE_MODEL=claude-sonnet-4-5
   ```
   To list the models available to your key:
   ```bash
   source .venv/bin/activate
   python -c "import anthropic, os; \
     [print(m.id) for m in anthropic.Anthropic().models.list(limit=100).data]"
   ```
   For a **faster / cheaper** demo, point generation at a Haiku model (see [Run modes](#run-modes)).

> **No credits?** You can still run the entire app end-to-end with a built-in stub — set
> `USE_FAKE_LLM=1` (see [Run modes](#run-modes)). Output is placeholder-quality but the full flow
> (generate → review → regenerate → sign-off → exports) works.

---

## Run the app

Two processes: the FastAPI backend on **port 8000** and the Vite dev server on **port 5173**
(the frontend proxies `/api` → `127.0.0.1:8000`).

```bash
# Terminal 1 — backend
cd backend && source .venv/bin/activate
uvicorn app.main:app --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

- API docs (Swagger): **http://127.0.0.1:8000/docs**
- App: **http://localhost:5173**

---

## Run modes

Generation cost/latency is driven by total output tokens, so pick a mode to suit your account tier.
All flags are environment variables passed to the backend.

| Mode                     | Command (from `backend/`, venv active)                                                                 | Notes                                                              |
| ------------------------ | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------ |
| **Quality** (default)    | `uvicorn app.main:app --port 8000`                                                                     | Sonnet + per-segment self-refine. Best drafts; slowest (~2–4 min). |
| **Fast interactive**     | `GENERATION_MODEL=claude-haiku-4-5-20251001 GENERATION_SINGLE_CALL=1 uvicorn app.main:app --port 8000` | Haiku + whole-script-in-one-call. ~30s. Great for demos.           |
| **Offline (no credits)** | `USE_FAKE_LLM=1 uvicorn app.main:app --port 8000`                                                      | Canned stub content. Instant, free, deterministic.                 |

> Replace `claude-haiku-4-5-20251001` with whatever Haiku model your account lists.

---

## Configuration

Set these in `backend/.env` or inline on the command line.

| Variable                 | Default                       | Purpose                                                      |
| ------------------------ | ----------------------------- | ------------------------------------------------------------ |
| `ANTHROPIC_API_KEY`      | —                             | **Required** for real generation/judging.                    |
| `GENERATION_MODEL`       | `claude-sonnet-4-5`           | Model used to write scripts.                                 |
| `GENERATION_TEMPERATURE` | `0.7`                         | Generation creativity.                                       |
| `JUDGE_MODEL`            | `claude-sonnet-4-5`           | Model used by the LLM-as-judge (may differ from generation). |
| `JUDGE_TEMPERATURE`      | `0.0`                         | Judge determinism.                                           |
| `DATABASE_URL`           | `sqlite:///./class_script.db` | Storage. Swap for Postgres by changing this URL.             |
| `GENERATION_SELF_REFINE` | `1`                           | `0` skips the per-segment critique-and-revise pass (faster). |
| `GENERATION_SINGLE_CALL` | `0`                           | `1` generates the whole script in one LLM call (fastest).    |
| `USE_FAKE_LLM`           | `0`                           | `1` uses the offline stub (no Anthropic calls).              |

---

## Using the app

1. **Submit a brief** — topic, ordered agenda (each item may carry optional time/kind hints),
   beginner/advanced split, duration, content/code ratio, and optional already-covered topics.
2. **Review validation** — the app surfaces feasibility, disclosed assumptions, and any **tensions**
   (e.g. "10 agenda items in 30 minutes") with concrete resolution options; pick one or proceed with
   a documented default.
3. **Generate** — produces a structured draft with an opening, per-agenda segments (talking points,
   code, checkpoints, a one-line rationale), transitions, per-segment time budgets, and a closing.
   A **faithfulness self-check** (coverage / timing / ratio / ordering) is shown up top.
4. **Human-in-the-loop review** — edit a segment (immutable new version), **regenerate** a single
   segment with an instruction (accept/reject the candidate), **lock** good segments, **request
   changes**, **regenerate the whole script** (locks preserved), and view **diffs**.
5. **Sign off** — approving writes a tamper-evident `content_hash` and freezes the script.
6. **Export the signal** — `GET /api/exports/preferences|edits|approved` (or the CLI) emit JSONL of
   the instructor's edits/approvals for later fine-tuning / evaluation.

---

## Tests

```bash
cd backend && source .venv/bin/activate
python -m pytest -q          # 65 tests, offline (no API key needed)
```

The pipeline is fully unit-tested against a deterministic `FakeLLM`, so tests never call the network.

---

## Evaluation harness

Turns generated scripts into a single **go/no-go** verdict plus diagnostics
(structural checks · LLM-as-judge with N=3 self-consistency · blind pairwise vs a golden script ·
level-adaptivity delta · judge calibration).

```bash
cd backend && source .venv/bin/activate

# Run the harness over the sample briefs -> report.json + report.md
python -m app.evals.runner --out report.json

# Track change vs a previous run (per-brief deltas)
python -m app.evals.runner --baseline report.json --out report_new.json
```

Exit code is non-zero if any draft is **no-go** (CI-friendly). The gate is
`structural pass AND judge overall ≥ 4.3 AND no dimension < 3.5` (configurable).

---

## Sample outputs

Pre-generated sample scripts live in [`samples/`](samples/): three distinct briefs, including a
**beginner/advanced pair** that differs _only_ in the audience split — see
[`samples/SUMMARY.md`](samples/SUMMARY.md) for the structural results and the measured
level-adaptivity delta (advanced reads denser, assumes more, and has deeper code on every axis).
Each brief has a readable `.md` and the raw `.script.json`.

Regenerate them two ways:

```bash
cd backend && source .venv/bin/activate

# A) Real pipeline via Claude (needs an API key). Writes scripts + a full eval report.
python -m app.evals.samples

# B) Offline, no credits: same pipeline (real planner + structural check) but the prose is
#    hand-authored, so it costs nothing and showcases target quality.
python -m app.evals.authored_samples
```

Option A writes `samples/report.json` + `samples/summary.md` with LLM-judge and pairwise scores;
option B writes `samples/SUMMARY.md` with the structural + adaptivity results (the committed set).

---

## Project structure

```
backend/
  app/
    api/            FastAPI routers: briefs, scripts, segments, review, exports
    schemas/        Pydantic DTOs (input contract + script/review types)
    models/         SQLModel tables: brief, script/segment, edit/approval
    pipeline/       validator, allocation, planner, generator, assembler, orchestrator
    llm/            provider-agnostic client, prompts, Anthropic + stub providers
    evals/          structural, rubric, judge, pairwise, gate, calibration,
                    adaptivity, advisory, runner, samples, datasets/
    services/       brief / script / review services
    cli/            export CLI
    config.py, db.py, main.py
  tests/            65 tests (validator, planner, generation, review, evals, API)
frontend/
  src/
    api/            typed client + types (mirror the backend schemas)
    pages/          BriefFormPage, ScriptViewPage
    components/     brief/ (form, consistency warnings) · script/ (segment card, bars, banners)
specs/              spec-driven docs per feature (spec.md / plan.md / tasks.md)
.specify/           project constitution (principles, tech constraints, data model)
```

This project is **spec-driven** (GitHub Spec Kit style): each feature has a `spec.md` (what/why),
`plan.md` (how), and `tasks.md`, governed by `.specify/memory/constitution.md`.

---

## How it maps to the assignment

| Requirement                                | Where                                                                                  |
| ------------------------------------------ | -------------------------------------------------------------------------------------- |
| Input contract + schema                    | `schemas/brief.py`; validation in `pipeline/validator.py`                              |
| Inconsistent inputs surfaced & resolved    | tension detection + resolution directives (validator)                                  |
| Faithfulness (coverage/timing/ratio/level) | deterministic planner + `evals/structural.py` self-check                               |
| Level adaptivity                           | audience-conditioned prompts + `evals/adaptivity.py` (beginner/advanced pair)          |
| Pedagogical soundness                      | concept ordering (introduce-before-use), checkpoints, transitions                      |
| Human-in-the-loop sign-off                 | `services/review_service.py`, `api/segments.py`, `api/review.py`, React review UI      |
| Partial regeneration                       | single-segment regenerate (frozen plan slot) + bulk regenerate honoring locks          |
| Edits captured as signal                   | immutable `Edit`/`Approval` events + JSONL exports (`api/exports.py`, `cli/export.py`) |
| Evaluation strategy                        | `evals/` (structural + judge + pairwise + gate + runner)                               |
| FastAPI backend + React frontend           | `backend/` + `frontend/`                                                               |

---

## Notes & limitations

- **Storage** is SQLite for simplicity; the repository pattern makes Postgres a config change.
- **Approved scripts are frozen** by blocking in-place edits; forking a new editable version is
  future work.
- The **golden set** for pairwise is a small, clearly-labeled hand-authored stand-in; swap in real
  instructor scripts under `backend/app/evals/datasets/golden/` to sharpen the pairwise signal.
- On a low API tier, prefer the **fast interactive** or **offline** run mode; the default
  (Sonnet + self-refine) is higher quality but slower.
- `backend/.env` (your key) and `class_script.db` are gitignored.

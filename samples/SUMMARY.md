# Sample outputs — structural evaluation

Generation model: **GitHub Copilot (Claude Opus 4.8) — authored via the pipeline planner**.
Timing, content/code ratio, segment kinds and concept ordering are set by the deterministic planner; the prose/code was authored by GitHub Copilot. Full LLM-judge and pairwise scores require an API key (`python -m app.evals.runner`).

| Brief | split (b/a) | duration | ratio | structural | timing | ratio-chk |
|---|---|---|---|---|---|---|
| indexing_advanced | 20/80 | 90 min | 40% code | PASS | ok | ok |
| indexing_beginner | 80/20 | 90 min | 40% code | PASS | ok | ok |
| python_decorators | 50/50 | 60 min | 50% code | PASS | ok | ok |

## Level adaptivity (beginner → advanced, same brief bar the split)

- reading level (avg words/sentence): beginner 12.82 → advanced 18.44 (Δ 5.62)
- assumed knowledge (avg concepts/segment): beginner 4.25 → advanced 8.25 (Δ 4.0)
- code depth (avg lines/code segment): beginner 9.0 → advanced 12.5 (Δ 3.5)

advanced deeper-or-equal on every axis: **True**

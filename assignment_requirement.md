# Class Script Authoring Pipeline

## 1. Context
At Scaler, every live class is delivered from a script  the running document an instructor uses to teach a session: what to say, what to explain, what to code live, when to pause for checks, and how long to spend on each piece. Today these scripts are written by hand. Authoring a good one is slow, the quality varies by author, and it is the single biggest bottleneck in scaling high-quality content.

We want a system that takes a short, structured brief from an instructor and drafts a teaching-ready class script  one the instructor can read, lightly edit, and approve, rather than write from scratch. The instructor stays in control and signs off on the final version; the system does the heavy lifting	 of the first (and second, and third) draft.

This assignment asks you to design and build that pipeline.

## 2. The Problem
Build a pipeline that converts a structured instructor brief into a teaching-ready class script.

The bar is explicit and deliberately hard: the generated script should be as close as possible to what a strong human instructor would have written themselves. A reviewing instructor should feel like they are editing a capable colleague's draft, not cleaning up a generic LLM dump. Closing the last 20% of that gap is most of the work, and a large part of how we will assess your submission.

## 3. Inputs (the instructor brief)
The instructor provides the following. Treat this as your input contract and define a clear schema for it.

1. Overall topic of the class — the subject of the session (e.g. "Indexing in PostgreSQL").
2. Agenda — the ordered list of things to be covered in the session.
3. Beginner vs Advanced split — the composition of the audience (e.g. 70% beginner / 30% advanced). This should shape depth, pacing, vocabulary, and how much foundational material is assumed.
4. Duration — total class length (e.g. 90 minutes). The script must realistically fit this budget.
5. Content vs Code ratio — how the session should be split between conceptual explanation and hands-on/live code (e.g. 60% content / 40% code). This drives structure and pacing.
6. Topics already covered (optional) — prior sessions or concepts the audience already knows. The script should treat these as assumed knowledge, avoid re-teaching them, and ideally make callbacks to them rather than re-deriving them.

Decide how to handle a missing optional field (6) and how to behave when inputs are internally inconsistent (e.g. a 30-minute duration against a 10-item agenda). Surfacing and resolving these tensions sensibly is part of the design.

## 4. Expected Output
A class script that an instructor could teach from. You own the exact format, but a strong script generally includes:

- An opening / hook and a one-line framing of what the session delivers.
- Per-agenda-item segments, each with the talking points / narrative the instructor will deliver, the depth calibrated to the beginner/advanced split, code walkthroughs or live-coding steps where the content/code ratio calls for them, and worked examples or analogies.
- Comprehension checkpoints — questions or quick exercises at sensible moments.
- Transitions between segments so the session flows rather than reading as disconnected sections.
- Time allocation per segment that sums to the requested duration.
- A closing / recap and a pointer to what comes next.

Make the output structured enough that an instructor can review and regenerate parts of it independently (see §5).

## 5. Core Requirements
Your pipeline must satisfy the following.

Faithfulness to the brief. The script covers every agenda item, fits the duration, respects the content/code ratio, and matches the audience level. None of these should be aspirational — they should be observable in the output and, ideally, checkable.

Level adaptivity. The same topic at 80% beginner should read meaningfully differently from the same topic at 80% advanced — in the explanations chosen, the assumed background, the pace, and the depth of the code. Demonstrate this difference.

Pedagogical soundness. Concepts should be introduced before they are used, build on each other, and be reinforced. The script should teach, not just enumerate facts.

Human-in-the-loop sign-off (required). A human instructor reviews and approves the final script before it is ever used. Design for this rather than treating it as an afterthought:

- Make the draft easy to review — clear structure, and ideally a short rationale for non-obvious choices (why this depth, why this example) so the reviewer can trust or challenge it.
- Support partial regeneration — let the instructor reject or request changes to a single segment without throwing away the whole script.
- Capture the instructor's edits and final sign-off as a first-class step. The edits the instructor makes are the most valuable signal the system produces; design so they can be captured for later use (see §7).

The system proposes; the human disposes. Nothing is "done" until a human approves it.

## 6. Testing & Evaluation Strategy
"As close to human-authored as possible" is the quality bar, and you cannot improve what you cannot measure. A meaningful part of this assignment is how you would test and evaluate the pipeline. We expect you to design (and, where practical, implement) an evaluation approach, not just hand-inspect a couple of outputs.

Address at least:

- Deterministic / structural checks — programmatic assertions that don't need a model: all agenda items present, timing sums to the requested duration within tolerance, content/code ratio within tolerance, no re-teaching of already-covered topics.
- Model-graded evaluation — an LLM-as-judge rubric scoring dimensions like coverage, level-appropriateness, pedagogical flow, tone, factual accuracy, and pacing. Be explicit about the rubric and how you guard against the judge being unreliable (e.g. calibration against human labels, position-bias controls).
- Comparison against human-authored scripts — assemble a small golden set of real instructor scripts and compare generated output against them, ideally via blind pairwise preference judged by instructors ("which of these two was written by a human?"). This most directly measures the stated bar.
- The evaluation dimensions you would track over time and how you'd turn them into a single go/no-go gate for whether a draft is good enough to send to an instructor.

We are looking for eval-driven thinking: a harness you could run on every prompt or model change to know whether quality moved up or down.

## 7. Deliverables

1. Working pipeline — a runnable application with a FastAPI backend and a React frontend that takes a brief and produces a script. The frontend should at minimum let an instructor submit a brief, view the generated script, and exercise the human-in-the-loop review and sign-off flow from §5. Production polish is not required.
2. Sample outputs — generated scripts for at least 2–3 distinct briefs, deliberately chosen to exercise different audience splits, durations, and content/code ratios (include at least one pair that differs only in the beginner/advanced split to show level adaptivity).
3. Evaluation harness — the tests/evals from §6, runnable, with results on your sample briefs.

## 8. Evaluation Criteria
We will assess your submission on:

- Output quality — are the generated scripts genuinely teachable and close to human-authored? This carries the most weight.
- Faithfulness to the brief — does the output actually respect level, duration, ratio, agenda, and prior coverage?
- Evaluation rigor — is there a credible, runnable way to know whether the system is good and whether a change helped or hurt?
- Human-in-the-loop design — is review, partial regeneration, and sign-off a real part of the system?
- Engineering quality — clean, readable, reasonably structured code; sensible handling of edge cases and bad input.

## 9. Constraints & Submission

- Stack: Python with FastAPI on the backend and React on the frontend. Model choice and supporting libraries (orchestration, eval tooling, storage) are up to you — tell us what you used and why. We are not looking for a finished product; we are looking for clear thinking and a working core that runs end-to-end.
- Scope: depth over breadth. A narrow pipeline that nails level adaptivity and has a real eval beats a sprawling one that hand-waves both.
- Submission: a Git repository (or zip) containing the code, sample outputs, and eval harness with a README explaining how to run it.

Good luck — we're excited to see how you think about this.

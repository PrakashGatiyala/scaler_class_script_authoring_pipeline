"""Offline/dev stub implementing :class:`app.llm.client.LLMClient` (no network).

Enabled via ``USE_FAKE_LLM=1``. Produces coherent, structured (but intentionally generic) content so
the full app — generate, review, regenerate, sign-off, exports, evals — runs end-to-end without
Anthropic credits. NOT for production quality.
"""

from __future__ import annotations

import json
import re

_DIMENSIONS = [
    "coverage",
    "level_appropriateness",
    "pedagogical_flow",
    "tone",
    "factual_accuracy",
    "pacing",
]


def _find(pattern: str, text: str, default: str = "") -> str:
    m = re.search(pattern, text)
    return m.group(1).strip() if m else default


class StubLLM:
    def complete(self, *, system, messages, model, temperature, max_tokens=4096) -> str:
        user = messages[-1]["content"] if messages else ""

        if "list the key concepts" in system:
            ids = re.findall(r"id=(\w+)", user)
            titles = re.findall(r"id=\w+:\s*(.+)", user)
            concepts = {}
            for i, item_id in enumerate(ids):
                title = titles[i] if i < len(titles) else item_id
                concepts[item_id] = [title.lower().strip()]
            return json.dumps({"concepts": concepts})

        if "opening a live class" in system:
            topic = _find(r"Topic:\s*(.+)", user, "today's topic")
            return json.dumps(
                {
                    "opening": (
                        f"Quick question before we start: when has {topic} bitten you in real "
                        f"code? Hold that thought. By the end of today you'll be able to reason "
                        f"about {topic} confidently and apply it in practice."
                    )
                }
            )

        if "closing a live class" in system:
            return json.dumps(
                {
                    "closing": (
                        "Let's recap the through-line: each piece built on the last. Next session "
                        "we'll push these ideas further and tackle the trickier edge cases."
                    )
                }
            )

        if "strict grader" in system:
            return json.dumps(
                {
                    "scores": {d: 4 for d in _DIMENSIONS},
                    "justifications": {d: "Solid and on-level for the audience." for d in _DIMENSIONS},
                }
            )

        if "compare two class scripts" in system:
            head = user.split("Script B:")[0]
            return json.dumps({"winner": "A" if "GOLDEN" in head else "B"})

        if "single pass" in system.lower():
            items = re.findall(r"index=(\d+): (.+?) \[(\w+),", user)
            segments = []
            for idx, title, kind in items:
                code_blocks = (
                    [{"language": "python", "code": "# live demo\nprint('hello')",
                      "walkthrough": ["type it live", "run it", "read the output"]}]
                    if kind in ("code", "mixed")
                    else []
                )
                segments.append(
                    {
                        "index": int(idx),
                        "body": f"Teaching **{title}**: open with the intuition, then a worked "
                        f"example, then a quick check for understanding.",
                        "code_blocks": code_blocks,
                        "checkpoints": [
                            {"kind": "question",
                             "prompt": f"In your own words, why does {title.lower()} matter?",
                             "answer": "Looking for the intuition."}
                        ],
                        "transition_out": "With that clear, let's build on it.",
                        "rationale": f"Depth and example chosen for the audience on '{title}'.",
                    }
                )
            return json.dumps(
                {
                    "opening": "A quick hook to frame why this session matters.",
                    "closing": "Recap of the through-line; next time we push further.",
                    "segments": segments,
                }
            )

        # Segment generation or self-refine.
        title = _find(r"Segment title:\s*(.+)", user, "this segment")
        topic = _find(r"Class topic:\s*(.+)", user, "the topic")
        kind = _find(r"Segment kind:\s*(\w+)", user, "content")
        introduce = _find(r"Concepts to INTRODUCE here:\s*(.+)", user, "")
        refined = "teaching editor" in system

        body = (
            f"Here's how I'll teach **{title}**. I'll open with the intuition, then make it "
            f"concrete with a worked example tied back to {topic}. "
            + (f"Key idea to land: {introduce}. " if introduce else "")
            + "I'll pause to check understanding before moving on."
        )
        if refined:
            body = "(Refined) " + body + " I tightened the wording and added a concrete analogy."

        code_blocks = []
        if kind in ("code", "mixed"):
            code_blocks = [
                {
                    "language": "sql" if "sql" in topic.lower() or "postgre" in topic.lower() else "python",
                    "code": "-- live-coded step\nSELECT 1;",
                    "walkthrough": ["Type it out live", "Run it", "Explain the result"],
                }
            ]

        return json.dumps(
            {
                "body": body,
                "code_blocks": code_blocks,
                "checkpoints": [
                    {
                        "kind": "question",
                        "prompt": f"In your own words, why does {title.lower()} matter here?",
                        "answer": "Looking for the intuition, not the textbook definition.",
                    }
                ],
                "transition_out": "With that clear, let's build on it in the next segment.",
                "rationale": f"Depth and example chosen to fit the audience for '{title}'.",
            }
        )

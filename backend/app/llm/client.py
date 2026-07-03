"""Provider-agnostic LLM client protocol and helpers.

The pipeline depends only on :class:`LLMClient`, so the provider (Anthropic Claude by default) and
the judge model (Feature 004) can be swapped or differ. Tests inject a fake client — no network.
"""

from __future__ import annotations

import json
import re
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    def complete(
        self,
        *,
        system: str,
        messages: list[dict],
        model: str,
        temperature: float,
        max_tokens: int = 4096,
    ) -> str: ...


def _loads_lenient(text: str) -> dict:
    """json.loads with fallbacks: strict=False (literal control chars) + trailing-comma repair."""
    candidates = [text, re.sub(r",(\s*[}\]])", r"\1", text)]
    last: json.JSONDecodeError | None = None
    for candidate in candidates:
        for strict in (True, False):
            try:
                return json.loads(candidate, strict=strict)
            except json.JSONDecodeError as exc:
                last = exc
    assert last is not None
    raise last


def extract_json(text: str) -> dict:
    """Best-effort parse of a JSON object from an LLM response.

    Handles bare JSON, ```json fenced blocks, leading/trailing prose, and (via strict=False)
    unescaped control characters that models often leave inside code strings.
    """
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return _loads_lenient(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return _loads_lenient(text[start : end + 1])
        raise


def _unescape_json_str(fragment: str) -> str:
    """Unescape a JSON string *value* (given without its surrounding quotes) into text, tolerating a
    truncated tail — e.g. a dangling backslash left by a response cut off mid-escape."""
    fragment = fragment.rstrip("\\")  # a lone trailing backslash would break json.loads
    try:
        return json.loads('"' + fragment + '"')
    except json.JSONDecodeError:
        return fragment.replace("\\n", "\n").replace('\\"', '"').replace("\\t", "\t")


def salvage_body(raw: str) -> dict:
    """Last resort when JSON won't parse: recover a readable ``body`` instead of dumping the raw
    blob. Handles both malformed-but-complete JSON and *truncated* responses — where the model was
    cut off mid-string so there is no closing quote — by reading from ``"body": "`` to end-of-text."""
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    match = re.search(r'"body"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
    if match:
        body = _unescape_json_str(match.group(1))
    else:
        opener = re.search(r'"body"\s*:\s*"', text)  # truncated: no closing quote on the value
        body = _unescape_json_str(text[opener.end() :]) if opener else text
    return {"body": body, "code_blocks": [], "checkpoints": [], "transition_out": "", "rationale": ""}


def get_llm() -> LLMClient:
    """Construct the default client from settings.

    When ``USE_FAKE_LLM`` is set (offline/dev), returns a canned stub so the whole app runs
    end-to-end without Anthropic credits; otherwise returns the Anthropic client.
    """
    from app.config import get_settings

    settings = get_settings()
    if settings.use_fake_llm:
        from app.llm.providers.stub_client import StubLLM

        return StubLLM()

    from app.llm.providers.anthropic_client import AnthropicClient

    return AnthropicClient(api_key=settings.anthropic_api_key)

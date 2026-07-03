"""Anthropic Claude implementation of :class:`app.llm.client.LLMClient`.

The ``anthropic`` SDK is imported lazily so the pipeline can be imported (and unit-tested with a
fake client) without the dependency or an API key.
"""

from __future__ import annotations


class AnthropicClient:
    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY is not set. Add it to backend/.env before using the "
                "Anthropic client."
            )
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self.last_stop_reason: str | None = None

    def complete(
        self,
        *,
        system: str,
        messages: list[dict],
        model: str,
        temperature: float,
        max_tokens: int = 4096,
    ) -> str:
        resp = self._client.messages.create(
            model=model,
            system=system,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        # Expose truncation so callers can retry more tersely (stop_reason == "max_tokens").
        self.last_stop_reason = getattr(resp, "stop_reason", None)
        return "".join(
            block.text for block in resp.content if getattr(block, "type", None) == "text"
        )

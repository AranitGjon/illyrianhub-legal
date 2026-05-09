"""LLM client with Claude primary and OpenAI fallback.

Both providers are called with the same `complete_json(system, user)`
interface so the agent code doesn't care which one ran.

Models:
- Claude: `claude-opus-4-7` for strategy / review, `claude-sonnet-4-6` for
  drafting. Configurable via env.
- OpenAI: whatever's set in OPENAI_FALLBACK_MODEL (default `gpt-4.1-mini`).

The fallback fires on:
- network / timeout errors
- HTTP 5xx / 429
- empty response
- JSON parse failures (after one retry on the primary)
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger("reno.llm")

CLAUDE_FAST_MODEL = os.getenv("CLAUDE_FAST_MODEL", "claude-sonnet-4-6")
CLAUDE_DEEP_MODEL = os.getenv("CLAUDE_DEEP_MODEL", "claude-opus-4-7")
OPENAI_FALLBACK_MODEL = os.getenv("OPENAI_FALLBACK_MODEL", "gpt-4.1-mini")

DEFAULT_MAX_TOKENS = 4096


@dataclass
class LLMResult:
    provider: str          # "claude" | "openai"
    model: str
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_cents: int = 0


class LLMError(RuntimeError):
    pass


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _try_parse_json(text: str) -> Optional[dict]:
    text = _strip_code_fences(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
        return None


def _call_claude(system: str, user: str, *, deep: bool, max_tokens: int) -> LLMResult:
    try:
        import anthropic
    except ImportError as e:
        raise LLMError("anthropic package not installed") from e

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise LLMError("ANTHROPIC_API_KEY not set")

    model = CLAUDE_DEEP_MODEL if deep else CLAUDE_FAST_MODEL
    client = anthropic.Anthropic(api_key=api_key)

    resp = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    parts = [b.text for b in resp.content if getattr(b, "type", "") == "text"]
    text = "\n".join(parts).strip()
    return LLMResult(
        provider="claude",
        model=model,
        text=text,
        tokens_in=getattr(resp.usage, "input_tokens", 0) or 0,
        tokens_out=getattr(resp.usage, "output_tokens", 0) or 0,
    )


def _call_openai(system: str, user: str, *, max_tokens: int) -> LLMResult:
    try:
        from openai import OpenAI
    except ImportError as e:
        raise LLMError("openai package not installed") from e

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise LLMError("OPENAI_API_KEY not set")

    client = OpenAI(api_key=api_key)
    model = OPENAI_FALLBACK_MODEL
    resp = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
    )
    text = (resp.choices[0].message.content or "").strip()
    usage = resp.usage
    return LLMResult(
        provider="openai",
        model=model,
        text=text,
        tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
        tokens_out=getattr(usage, "completion_tokens", 0) or 0,
    )


def complete_json(
    system: str,
    user: str,
    *,
    deep: bool = False,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> tuple[dict, LLMResult]:
    """Call Claude with one retry, fall back to OpenAI, return parsed JSON."""
    last_error: Optional[Exception] = None
    for attempt in range(2):
        try:
            res = _call_claude(system, user, deep=deep, max_tokens=max_tokens)
            parsed = _try_parse_json(res.text)
            if parsed is not None:
                return parsed, res
            log.warning("claude returned non-JSON (attempt %d), retrying", attempt + 1)
            time.sleep(1)
        except Exception as e:  # noqa: BLE001 — we want to fall through to OpenAI
            last_error = e
            log.warning("claude call failed (attempt %d): %s", attempt + 1, e)
            time.sleep(2 ** attempt)

    log.warning("falling back to OpenAI: %s", last_error)
    res = _call_openai(system, user, max_tokens=max_tokens)
    parsed = _try_parse_json(res.text)
    if parsed is None:
        raise LLMError(f"both providers returned non-JSON. last text: {res.text[:200]!r}")
    return parsed, res

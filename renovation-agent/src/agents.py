"""One function per agent. Each loads its prompt from prompts/, builds the
shared niche+voice context, calls the LLM, and returns the parsed JSON
plus the LLMResult (for usage / cost tracking)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .llm import LLMResult, complete_json

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "prompts"
CONFIG = ROOT / "config"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _shared_context() -> str:
    """Niche + voice — prepended to every system prompt."""
    return (
        "## Niche configuration (niche.yaml)\n\n"
        f"{_read(CONFIG / 'niche.yaml')}\n\n"
        "## Brand voice (brand_voice.md)\n\n"
        f"{_read(CONFIG / 'brand_voice.md')}\n"
    )


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d (%A)")


def run_research(
    *,
    recent_topics: list[str],
    analytics_summary: Optional[dict] = None,
) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "research_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {
            "current_date": _today(),
            "recent_topics": recent_topics,
            "analytics_summary": analytics_summary or {},
        },
        indent=2,
    )
    return complete_json(system, user, deep=True, max_tokens=6000)


def run_strategy(
    *,
    ideas: list[dict],
    slots_to_fill: list[dict],
    analytics_summary: Optional[dict] = None,
) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "strategy_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {
            "current_date": _today(),
            "current_weekday": datetime.now().strftime("%A"),
            "ideas": ideas,
            "slots_to_fill": slots_to_fill,
            "analytics_summary": analytics_summary or {},
        },
        indent=2,
    )
    return complete_json(system, user, deep=True, max_tokens=4000)


def run_writing(*, selection: dict) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "writing_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {"current_date": _today(), "selection": selection}, indent=2
    )
    return complete_json(system, user, deep=False, max_tokens=2500)


def run_visual(
    *, draft: dict, available_tools: Optional[list[str]] = None
) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "visual_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {
            "draft": draft,
            "available_tools": available_tools
            or ["sora", "runway", "pika", "image", "canva", "capcut"],
        },
        indent=2,
    )
    return complete_json(system, user, deep=False, max_tokens=2500)


def run_analytics(
    *,
    posts: list[dict],
    funnel: dict,
    window_days: int = 14,
) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "analytics_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {
            "current_date": _today(),
            "window_days": window_days,
            "posts": posts,
            "funnel": funnel,
        },
        indent=2,
    )
    return complete_json(system, user, deep=True, max_tokens=4000)


def run_funnel(
    *, target: str, analytics_diagnosis: Optional[dict] = None,
    current_assets: Optional[dict] = None,
) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "funnel_agent.md") + "\n\n" + _shared_context()
    user = json.dumps(
        {
            "target": target,
            "analytics_diagnosis": analytics_diagnosis or {},
            "current_assets": current_assets or {},
        },
        indent=2,
    )
    return complete_json(system, user, deep=True, max_tokens=4000)


def run_sales(*, mode: str, payload: dict) -> tuple[dict, LLMResult]:
    system = _read(PROMPTS / "sales_agent.md") + "\n\n" + _shared_context()
    user = json.dumps({"mode": mode, "payload": payload}, indent=2)
    return complete_json(system, user, deep=True, max_tokens=3500)

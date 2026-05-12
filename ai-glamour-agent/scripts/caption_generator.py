"""Caption generator.

Pulls from /captions/caption_templates.json. Optional Claude integration
is included as a hook (CLAUDE_API_KEY env var) — when unset, we just
sample from the canned templates and append the AI-disclosure tag.

Captions are always returned with a mandatory disclosure tag appended, so
nothing posted from this pipeline can pretend the persona is human.
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_PATH = ROOT / "captions" / "caption_templates.json"


def _load() -> dict[str, Any]:
    with TEMPLATES_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _disclosure_tag(templates: dict[str, Any], rng: random.Random) -> str:
    return rng.choice(templates["disclosure_tag_options"])


def from_templates(category: str, count: int = 1, seed: int | None = None) -> list[str]:
    templates = _load()
    rng = random.Random(seed)
    if category not in templates["categories"]:
        raise ValueError(
            f"Unknown caption category {category!r}. "
            f"Valid: {sorted(templates['categories'].keys())}"
        )
    pool = templates["categories"][category]
    out: list[str] = []
    for _ in range(count):
        caption = rng.choice(pool)
        out.append(f"{caption} {_disclosure_tag(templates, rng)}")
    return out


def from_claude(category: str, count: int, prompt_context: str | None = None) -> list[str]:
    """Optional: call Claude to draft fresh captions in-tone.

    Requires CLAUDE_API_KEY. Falls back to template captions on any error.
    """
    if not os.environ.get("CLAUDE_API_KEY"):
        return from_templates(category, count)
    try:
        import anthropic  # type: ignore[import-not-found]
    except ImportError:
        return from_templates(category, count)

    templates = _load()
    rules = "\n".join(f"- {r}" for r in templates["rules"])
    examples = "\n".join(f"- {ex}" for ex in templates["categories"][category])
    system = (
        "You write short social captions for a clearly-disclosed fictional AI "
        "glamour persona. You follow these rules strictly:\n" + rules
    )
    user = (
        f"Draft {count} captions for the '{category}' category. "
        f"Match this tone, keep each under 10 words, no emojis unless asked. "
        f"Examples:\n{examples}\n"
        f"{'Image context: ' + prompt_context if prompt_context else ''}"
    )
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=400,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
    rng = random.Random()
    lines = [ln.strip(" -•\t") for ln in text.splitlines() if ln.strip()]
    return [f"{ln} {_disclosure_tag(templates, rng)}" for ln in lines[:count]]


def _cli() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--category", required=True)
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--use-claude", action="store_true")
    p.add_argument("--context", default=None, help="Optional prompt context for Claude")
    args = p.parse_args()
    if args.use_claude:
        captions = from_claude(args.category, args.count, args.context)
    else:
        captions = from_templates(args.category, args.count, args.seed)
    for c in captions:
        print(c)


if __name__ == "__main__":
    _cli()

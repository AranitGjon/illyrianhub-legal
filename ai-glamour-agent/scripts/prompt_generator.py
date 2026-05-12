"""Prompt generator for the AI glamour agent.

Loads the active persona and prompt templates, and emits a fully-formed
text prompt (and matching negative prompt list) for an image generator.

The identity-lock phrase from the persona is injected into every prompt
so the model is biased toward keeping the same face across generations.

CLI:
    python -m scripts.prompt_generator --category boudoir_non_nude
    python -m scripts.prompt_generator --category city_night --count 5
    python -m scripts.prompt_generator --all-categories --count 5 --out prompts/starter_prompts.json
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"
TEMPLATES_PATH = ROOT / "prompts" / "prompt_templates.json"


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_persona(persona_id: str | None = None) -> dict[str, Any]:
    settings = _load_json(SETTINGS_PATH)
    pid = persona_id or settings["active_persona"]
    return _load_json(ROOT / "personas" / f"{pid}.json")


def load_templates() -> dict[str, Any]:
    return _load_json(TEMPLATES_PATH)


@dataclass
class GeneratedPrompt:
    category: str
    prompt: str
    negative_prompt: str
    setting: str
    outfit: str
    pose: str
    persona_id: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_prompt(
    category: str,
    persona: dict[str, Any],
    templates: dict[str, Any],
    rng: random.Random | None = None,
) -> GeneratedPrompt:
    rng = rng or random.Random()
    if category not in templates["categories"]:
        raise ValueError(
            f"Unknown category {category!r}. "
            f"Valid: {sorted(templates['categories'].keys())}"
        )

    cat = templates["categories"][category]
    setting = rng.choice(cat["settings"])
    outfit = rng.choice(cat["outfits"])
    pose = rng.choice(cat["poses"])

    persona_negatives = persona.get("always_exclude_in_prompts", [])
    template_negatives = templates.get("global_negatives", [])
    negatives = sorted({*persona_negatives, *template_negatives})

    prompt_text = templates["base_template"].format(
        identity_lock=persona["identity_lock_phrase"],
        outfit=outfit,
        setting=setting,
        pose=pose,
        expression=templates["default_expression"],
        lighting=templates["default_lighting"],
        camera=templates["default_camera"],
        style_notes=templates["default_style_notes"],
        negatives=", ".join(negatives),
    )

    return GeneratedPrompt(
        category=category,
        prompt=prompt_text,
        negative_prompt=", ".join(negatives),
        setting=setting,
        outfit=outfit,
        pose=pose,
        persona_id=persona["id"],
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def generate_batch(
    category: str,
    count: int,
    persona: dict[str, Any] | None = None,
    templates: dict[str, Any] | None = None,
    seed: int | None = None,
) -> list[GeneratedPrompt]:
    persona = persona or load_persona()
    templates = templates or load_templates()
    rng = random.Random(seed)
    return [build_prompt(category, persona, templates, rng) for _ in range(count)]


def generate_all_categories(count_per_category: int, seed: int | None = None) -> list[GeneratedPrompt]:
    persona = load_persona()
    templates = load_templates()
    rng = random.Random(seed)
    out: list[GeneratedPrompt] = []
    for cat in templates["categories"]:
        for _ in range(count_per_category):
            out.append(build_prompt(cat, persona, templates, rng))
    return out


def _cli() -> None:
    parser = argparse.ArgumentParser(description="Generate image prompts for the active persona.")
    parser.add_argument("--category", help="Category id, e.g. boudoir_non_nude")
    parser.add_argument("--all-categories", action="store_true")
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--out", help="Optional output JSON path")
    args = parser.parse_args()

    if args.all_categories:
        prompts = generate_all_categories(args.count, seed=args.seed)
    else:
        if not args.category:
            parser.error("--category or --all-categories required")
        prompts = generate_batch(args.category, args.count, seed=args.seed)

    payload = [p.to_dict() for p in prompts]
    text = json.dumps(payload, indent=2)
    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = ROOT / out_path
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote {len(payload)} prompt(s) -> {out_path}")
    else:
        print(text)


if __name__ == "__main__":
    _cli()

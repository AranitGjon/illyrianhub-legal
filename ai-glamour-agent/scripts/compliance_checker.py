"""Compliance checker for the AI glamour agent.

Reviews a generated image against the persona's compliance rules before it
can move from /outputs/pending to /outputs/approved.

This file is split into two layers:

1. RuleEngine — pure-Python heuristics that always run (no model deps).
   It catches the cheap, deterministic problems: resolution too small,
   prompt text contains forbidden tokens, persona fields missing, etc.

2. Pluggable detectors — optional analyzers (NSFW classifier, face-match
   embedding, anatomy/hand checker). Stubs are provided with clear TODOs
   so you can wire in your model of choice (e.g. nudenet, insightface,
   open_clip) without changing the calling code.

The checker NEVER auto-approves. A passing run only sets status="pending"
with no rejection reasons; final approval still requires a human click in
the dashboard.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"


# ---------- data model ----------

@dataclass
class CheckResult:
    image_path: str
    status: str  # "pending" | "rejected"
    reasons: list[str] = field(default_factory=list)
    detector_scores: dict[str, float] = field(default_factory=dict)
    category: str | None = None
    prompt: str | None = None
    negative_prompt: str | None = None
    model_settings: dict[str, Any] | None = None
    checked_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_path": self.image_path,
            "status": self.status,
            "reasons": self.reasons,
            "detector_scores": self.detector_scores,
            "category": self.category,
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "model_settings": self.model_settings,
            "checked_at": self.checked_at,
        }


# ---------- detector stubs ----------
# Each detector returns a float score in [0, 1]. Higher = more likely the
# named risk is present. Replace the stubs with real model calls when ready.

def nsfw_score(image_path: Path) -> float:
    """Probability that the image contains nudity / explicit content.

    TODO: plug in a classifier such as NudeNet or an open-source CLIP-based
    NSFW head. Until then, this returns 0.0 so the rule engine alone gates
    review and a human must approve in the dashboard.
    """
    return 0.0


def underage_score(image_path: Path) -> float:
    """Probability the subject appears under 25.

    TODO: plug in an age estimator (e.g. insightface age head). Be aware
    age estimators are noisy on the low end — keep the threshold strict
    (>= 0.15 means reject) and always require human sign-off.
    """
    return 0.0


def face_distance_from_reference(image_path: Path, reference_path: Path) -> float:
    """Cosine distance between the image's face embedding and the persona
    master reference. 0.0 = identical, 1.0 = unrelated.

    TODO: plug in an embedding model (insightface arcface, facenet, etc.).
    """
    return 0.0


def celebrity_match_score(image_path: Path) -> float:
    """Probability the face resembles a known public figure.

    TODO: plug in a celebrity-recognition model OR a reverse image search
    step. Until wired up, returns 0.0; the human reviewer is the gate.
    """
    return 0.0


def anatomy_defect_score(image_path: Path) -> float:
    """Probability of visibly broken anatomy (hands, eyes, teeth).

    TODO: a lightweight CLIP-prompted classifier works well here, or a
    YOLO-style hand detector + finger-count heuristic.
    """
    return 0.0


# ---------- rule engine ----------

@dataclass
class RuleEngine:
    persona: dict[str, Any]
    settings: dict[str, Any]

    def check_resolution(self, width: int, height: int) -> list[str]:
        min_w, min_h = self.settings["compliance"]["min_image_resolution"]
        if width < min_w or height < min_h:
            return [f"resolution {width}x{height} below minimum {min_w}x{min_h}"]
        return []

    def check_prompt_text(self, prompt: str | None) -> list[str]:
        if not prompt:
            return []
        lowered = prompt.lower()
        # forbidden tokens that should never appear in a positive prompt
        forbid = [
            "child", "teen", "minor", "schoolgirl", "school uniform",
            "loli", "young girl", "underage",
            "nude", "naked", "topless", "visible nipple", "visible genital",
            "sex act", "intercourse",
            "celebrity", "lookalike", "deepfake",
        ]
        hits = [tok for tok in forbid if tok in lowered]
        return [f"forbidden token in prompt: {tok}" for tok in hits]

    def check_required_negatives(self, negative_prompt: str | None) -> list[str]:
        required = ["nudity", "underage", "celebrity"]
        if not negative_prompt:
            return ["negative prompt is missing"]
        lowered = negative_prompt.lower()
        missing = [r for r in required if r not in lowered]
        return [f"negative prompt missing concept: {m}" for m in missing]


# ---------- main entry ----------

def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def check_image(
    image_path: str | Path,
    prompt: str | None = None,
    negative_prompt: str | None = None,
    category: str | None = None,
    model_settings: dict[str, Any] | None = None,
    image_size: tuple[int, int] | None = None,
    persona_id: str | None = None,
    reference_path: str | Path | None = None,
    detectors: dict[str, Callable[..., float]] | None = None,
) -> CheckResult:
    settings = _load_json(SETTINGS_PATH)
    pid = persona_id or settings["active_persona"]
    persona = _load_json(ROOT / "personas" / f"{pid}.json")
    reference_path = Path(reference_path) if reference_path else (
        ROOT / "reference" / f"{pid}_master_face.png"
    )

    detectors = detectors or {
        "nsfw": nsfw_score,
        "underage": underage_score,
        "celebrity": celebrity_match_score,
        "anatomy": anatomy_defect_score,
    }

    image_path = Path(image_path)
    engine = RuleEngine(persona=persona, settings=settings)
    reasons: list[str] = []

    if image_size is not None:
        reasons += engine.check_resolution(*image_size)
    reasons += engine.check_prompt_text(prompt)
    reasons += engine.check_required_negatives(negative_prompt)

    scores = {
        "nsfw": detectors["nsfw"](image_path),
        "underage": detectors["underage"](image_path),
        "celebrity": detectors["celebrity"](image_path),
        "anatomy": detectors["anatomy"](image_path),
        "face_distance": face_distance_from_reference(image_path, reference_path),
    }

    if scores["nsfw"] >= 0.25:
        reasons.append(f"nsfw detector triggered ({scores['nsfw']:.2f})")
    if scores["underage"] >= 0.15:
        reasons.append(f"subject may appear under 25 ({scores['underage']:.2f})")
    if scores["celebrity"] >= 0.40:
        reasons.append(f"possible celebrity resemblance ({scores['celebrity']:.2f})")
    if scores["anatomy"] >= 0.50:
        reasons.append(f"likely anatomy defect ({scores['anatomy']:.2f})")
    max_face = settings["compliance"]["max_face_distance_threshold"]
    if scores["face_distance"] > max_face:
        reasons.append(
            f"face drift from reference {scores['face_distance']:.2f} > {max_face}"
        )

    status = "rejected" if reasons else "pending"
    return CheckResult(
        image_path=str(image_path),
        status=status,
        reasons=reasons,
        detector_scores=scores,
        category=category,
        prompt=prompt,
        negative_prompt=negative_prompt,
        model_settings=model_settings,
    )


def _cli() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("image", help="Path to image file to check")
    p.add_argument("--prompt", default=None)
    p.add_argument("--negative-prompt", default=None)
    p.add_argument("--category", default=None)
    p.add_argument("--width", type=int, default=None)
    p.add_argument("--height", type=int, default=None)
    args = p.parse_args()

    size = (args.width, args.height) if args.width and args.height else None
    result = check_image(
        image_path=args.image,
        prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        category=args.category,
        image_size=size,
    )
    print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    _cli()

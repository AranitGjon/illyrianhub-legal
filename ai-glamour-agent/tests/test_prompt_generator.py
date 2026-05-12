"""Lightweight tests that run without external deps."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import compliance_checker, prompt_generator  # noqa: E402


def test_prompt_contains_identity_lock_and_negatives():
    persona = prompt_generator.load_persona()
    templates = prompt_generator.load_templates()
    p = prompt_generator.build_prompt("city_night", persona, templates)
    assert "Alessia Vale" in p.prompt
    assert "age 28" in p.prompt
    assert "nudity" in p.negative_prompt
    assert "underage" in p.negative_prompt
    assert "celebrity" in p.negative_prompt


def test_prompt_generator_seed_is_deterministic():
    a = prompt_generator.generate_batch("boudoir_non_nude", 3, seed=7)
    b = prompt_generator.generate_batch("boudoir_non_nude", 3, seed=7)
    assert [x.prompt for x in a] == [x.prompt for x in b]


def test_compliance_rejects_forbidden_token_in_prompt():
    res = compliance_checker.check_image(
        image_path="/tmp/does-not-exist.png",
        prompt="nude woman, schoolgirl outfit",
        negative_prompt="nudity, underage, celebrity",
    )
    assert res.status == "rejected"
    assert any("forbidden token" in r for r in res.reasons)


def test_compliance_requires_negatives():
    res = compliance_checker.check_image(
        image_path="/tmp/does-not-exist.png",
        prompt="elegant editorial portrait",
        negative_prompt="",
    )
    assert res.status == "rejected"
    assert any("negative prompt" in r for r in res.reasons)


def test_compliance_clean_prompt_is_pending_not_approved():
    res = compliance_checker.check_image(
        image_path="/tmp/does-not-exist.png",
        prompt="elegant editorial portrait of a confident woman",
        negative_prompt="nudity, underage, celebrity, deepfake",
    )
    # Even a perfectly clean prompt only reaches "pending" — never auto-approved.
    assert res.status == "pending"
    assert res.reasons == []


if __name__ == "__main__":
    import traceback
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except Exception:
                failed += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    raise SystemExit(failed)

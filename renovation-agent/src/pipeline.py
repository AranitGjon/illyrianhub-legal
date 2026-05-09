"""Daily pipeline orchestrator.

Run order:
  1. Research agent → 20 ideas
  2. Strategy agent → fills today's slots
  3. Writing agent → one call per filled slot (parallelizable, but kept
     sequential for simplicity and rate-limit safety)
  4. Visual agent → one call per draft that needs a visual
  5. Persist everything to SQLite + JSON in data/<date>/

Approval gates: nothing here posts. The pipeline writes drafts with
status='draft'. A human (or an n8n approval workflow) flips them to
'approved' before the scheduler picks them up.
"""
from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from . import agents, storage

log = logging.getLogger("reno.pipeline")

# Default daily slot manifest. Mondays add a thread; Fridays add the
# weekly newsletter.
def slots_for_today() -> list[dict]:
    weekday = datetime.now().weekday()  # Mon=0, Sun=6
    slots: list[dict] = [
        {"platform": "x", "format": "post"} for _ in range(5)
    ]
    slots.append({"platform": "tiktok", "format": "short_script"})
    if weekday == 0:  # Monday
        slots.append({"platform": "x", "format": "thread"})
    if weekday == 4:  # Friday
        slots.append({"platform": "newsletter", "format": "email"})
    return slots


# Approval gates — these draft fields cause the pipeline to flag the
# draft `requires_approval=True` even though every draft already needs
# human approval before posting. These are extra-loud flags.
HARD_FLAGS = (
    "specific_pricing",          # any "$X for your project" pattern
    "code_or_permit_assertion",  # "you need a Type-2 permit" — flag
    "company_named_negatively",  # named contractor dunked on
)


def _flag_review(draft: dict) -> list[str]:
    """Cheap heuristic flagger run on top of the writing agent's self-check."""
    flags: list[str] = []
    body = (draft.get("body") or "").lower()
    self_check = draft.get("self_check") or {}
    if not self_check.get("voice_passes", True):
        flags.append("voice_check_failed")
    if not self_check.get("no_specific_pricing_for_reader_project", True):
        flags.append("specific_pricing")
    if not self_check.get("no_unverified_legal_or_code_claim", True):
        flags.append("code_or_permit_assertion")
    if not self_check.get("no_named_contractor_dunked_on", True):
        flags.append("company_named_negatively")
    # heuristic: specific dollar amount addressed to "your"
    if "$" in body and "your" in body and "project" in body:
        flags.append("specific_pricing_heuristic")
    return flags


def run_daily(*, dry_run: bool = False) -> dict:
    log.info("daily run starting (dry_run=%s)", dry_run)
    storage.init_db()
    run_dir = storage.today_run_dir()

    # 1. Research
    log.info("→ research agent")
    research_out, research_meta = agents.run_research(
        recent_topics=storage.recent_topics(days=30),
    )
    storage.write_run_artifacts(run_dir, "01_research", research_out)
    ideas = research_out.get("ideas", [])
    if not ideas:
        log.error("research returned no ideas; aborting")
        return {"status": "error", "stage": "research"}

    idea_ids: list[str] = []
    for idea in ideas:
        idea_ids.append(storage.save_idea(idea))

    # 2. Strategy
    log.info("→ strategy agent")
    strategy_out, strategy_meta = agents.run_strategy(
        ideas=ideas, slots_to_fill=slots_for_today()
    )
    storage.write_run_artifacts(run_dir, "02_strategy", strategy_out)
    selections = strategy_out.get("selections", [])
    if not selections:
        log.error("strategy returned no selections; aborting")
        return {"status": "error", "stage": "strategy"}

    # 3. Writing
    log.info("→ writing agent x %d", len(selections))
    drafts: list[dict] = []
    for i, sel in enumerate(selections):
        idea = ideas[sel["idea_index"]] if sel.get("idea_index") is not None and sel["idea_index"] < len(ideas) else {}
        sel_with_idea = dict(sel, idea=idea, notes_for_writer=strategy_out.get("notes_for_writer", []))
        try:
            draft, _ = agents.run_writing(selection=sel_with_idea)
        except Exception as e:  # noqa: BLE001
            log.warning("writing agent failed on selection %d: %s", i, e)
            continue
        draft["_selection_priority"] = sel.get("priority", 99)
        draft["_review_flags"] = _flag_review(draft)
        drafts.append(draft)
        storage.write_run_artifacts(run_dir, f"03_draft_{i + 1:02d}", draft)
        if not dry_run:
            idea_id = idea_ids[sel["idea_index"]] if sel.get("idea_index") is not None else None
            storage.save_draft(draft, idea_id=idea_id)

    # 4. Visuals (only for video-format drafts; X posts are mostly text)
    log.info("→ visual agent")
    visual_briefs: list[dict] = []
    video_formats = {"short_script", "reel", "carousel"}
    for j, draft in enumerate(drafts):
        if draft.get("format") not in video_formats:
            continue
        try:
            brief, _ = agents.run_visual(draft=draft)
        except Exception as e:  # noqa: BLE001
            log.warning("visual agent failed on draft %d: %s", j, e)
            continue
        visual_briefs.append(brief)
        storage.write_run_artifacts(run_dir, f"04_visual_{j + 1:02d}", brief)
        if not dry_run:
            storage.save_visual(brief)

    # 5. Summary
    summary = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "ideas_count": len(ideas),
        "selections_count": len(selections),
        "drafts_count": len(drafts),
        "visuals_count": len(visual_briefs),
        "review_flags_total": sum(len(d.get("_review_flags", [])) for d in drafts),
        "drafts_needing_attention": [
            {"priority": d.get("_selection_priority"), "platform": d.get("platform"),
             "format": d.get("format"), "flags": d.get("_review_flags")}
            for d in drafts if d.get("_review_flags")
        ],
        "run_dir": str(run_dir),
    }
    storage.write_run_artifacts(run_dir, "00_summary", summary)
    log.info("done. summary: %s", summary)
    return {"status": "ok", **summary}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    result = run_daily(dry_run="--dry-run" in sys.argv)
    sys.exit(0 if result.get("status") == "ok" else 1)

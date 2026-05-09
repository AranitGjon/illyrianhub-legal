"""Daily pipeline orchestrator — fully automated.

Run order:
  1. Research agent → 20 ideas
  2. Strategy agent → fills today's slots
  3. Writing agent → one call per slot, with one rewrite if confidence
     is borderline. Drafts that still don't pass self-check are skipped.
  4. Visual agent → one call per draft that needs a visual
  5. Auto-post: any draft with ship_decision=='ship' and confidence
     above threshold goes straight to the scheduler. The runtime never
     waits for human approval.

Self-check is the gate, not human approval. The writing agent grades
its own output; the runtime obeys the grade. The same applies to the
sales agent (replies, lead qualification, bid reviews). See
prompts/*.md for each agent's auto-ship rules.
"""
from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from typing import Optional

from . import agents, posting, storage

log = logging.getLogger("reno.pipeline")

REWRITE_CONFIDENCE_FLOOR = float(os.getenv("REWRITE_CONFIDENCE_FLOOR", "0.65"))


def slots_for_today() -> list[dict]:
    """Default daily slot manifest. Mondays add a thread; Fridays add the
    weekly newsletter."""
    weekday = datetime.now().weekday()  # Mon=0, Sun=6
    slots: list[dict] = [{"platform": "x", "format": "post"} for _ in range(5)]
    slots.append({"platform": "tiktok", "format": "short_script"})
    if weekday == 0:
        slots.append({"platform": "x", "format": "thread"})
    if weekday == 4:
        slots.append({"platform": "newsletter", "format": "email"})
    return slots


def _draft_passes(draft: dict) -> bool:
    """A draft passes if every self_check field is True and ship_decision is 'ship'."""
    sc = draft.get("self_check") or {}
    if any(v is False for v in sc.values()):
        return False
    if draft.get("ship_decision") != "ship":
        return False
    return True


def _write_with_rewrite(selection: dict) -> Optional[dict]:
    """Call the writing agent. If it asks to rewrite, call once more
    with the prior draft attached. Return None if it ends up skipping."""
    try:
        draft, _ = agents.run_writing(selection=selection)
    except Exception as e:  # noqa: BLE001
        log.warning("writing agent failed: %s", e)
        return None

    decision = draft.get("ship_decision")
    confidence = float(draft.get("confidence") or 0)

    if decision == "ship" and _draft_passes(draft):
        return draft

    if decision == "skip" or confidence < REWRITE_CONFIDENCE_FLOOR:
        log.info("skipping draft (decision=%s, confidence=%s)", decision, confidence)
        return None

    log.info("rewrite_once requested (confidence=%s); calling writing agent again", confidence)
    rewrite_selection = dict(selection, prior_draft=draft, rewrite_round=1)
    try:
        draft2, _ = agents.run_writing(selection=rewrite_selection)
    except Exception as e:  # noqa: BLE001
        log.warning("writing agent rewrite failed: %s", e)
        return None

    if draft2.get("ship_decision") == "ship" and _draft_passes(draft2):
        return draft2
    log.info("draft still not ship-quality after rewrite; skipping")
    return None


def run_daily(*, dry_run: bool = False) -> dict:
    log.info("daily run starting (dry_run=%s, post_automatically=%s)",
             dry_run, posting.POST_AUTOMATICALLY)
    storage.init_db()
    run_dir = storage.today_run_dir()

    # 1. Research
    log.info("→ research agent")
    research_out, _ = agents.run_research(recent_topics=storage.recent_topics(days=30))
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
    strategy_out, _ = agents.run_strategy(
        ideas=ideas, slots_to_fill=slots_for_today()
    )
    storage.write_run_artifacts(run_dir, "02_strategy", strategy_out)
    selections = strategy_out.get("selections", [])
    if not selections:
        log.error("strategy returned no selections; aborting")
        return {"status": "error", "stage": "strategy"}

    # 3. Writing (with rewrite loop) + 4. Visual + 5. Auto-post
    log.info("→ writing agent x %d (with rewrite-on-low-confidence)", len(selections))
    drafts: list[dict] = []
    posted: list[dict] = []
    skipped: list[dict] = []
    video_formats = {"short_script", "reel", "carousel"}

    for i, sel in enumerate(selections):
        idx = sel.get("idea_index")
        idea = ideas[idx] if idx is not None and idx < len(ideas) else {}
        sel_with_idea = dict(
            sel, idea=idea, notes_for_writer=strategy_out.get("notes_for_writer", [])
        )

        draft = _write_with_rewrite(sel_with_idea)
        if draft is None:
            skipped.append({"idea_index": idx, "reason": "writing self-check rejected"})
            continue

        drafts.append(draft)
        storage.write_run_artifacts(run_dir, f"03_draft_{i + 1:02d}", draft)
        if not dry_run:
            idea_id = idea_ids[idx] if idx is not None else None
            storage.save_draft(draft, idea_id=idea_id)

        # 4. Visual brief if the format calls for one
        if draft.get("format") in video_formats:
            try:
                brief, _ = agents.run_visual(draft=draft)
            except Exception as e:  # noqa: BLE001
                log.warning("visual agent failed on draft %d: %s", i, e)
                brief = None
            if brief is not None:
                storage.write_run_artifacts(run_dir, f"04_visual_{i + 1:02d}", brief)
                if not dry_run:
                    storage.save_visual(brief)

        # 5. Auto-post (gated by env + ship_decision + confidence)
        try:
            post_result = posting.auto_post(draft)
        except posting.PostingError as e:
            log.warning("posting failed for draft %d: %s", i, e)
            post_result = {"posted": False, "error": str(e)}
        if post_result.get("posted"):
            posted.append({
                "platform": draft.get("platform"),
                "format": draft.get("format"),
                "provider": post_result.get("provider"),
                "response": post_result.get("response"),
            })

    # Summary
    summary = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "ideas_count": len(ideas),
        "selections_count": len(selections),
        "drafts_shipped": len(drafts),
        "drafts_skipped": len(skipped),
        "posts_sent": len(posted),
        "post_automatically": posting.POST_AUTOMATICALLY,
        "skipped": skipped,
        "run_dir": str(run_dir),
    }
    storage.write_run_artifacts(run_dir, "00_summary", summary)
    log.info("done. summary: %s", summary)
    return {"status": "ok", **summary}


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    result = run_daily(dry_run="--dry-run" in sys.argv)
    sys.exit(0 if result.get("status") == "ok" else 1)

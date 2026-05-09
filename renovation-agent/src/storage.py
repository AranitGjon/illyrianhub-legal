"""SQLite + JSON store. Schema mirrors a subset of schema/schema.sql.

Postgres / Supabase swap-in: replace the connection in `_conn()` and the
DDL in `init_db()` with a psycopg2 connection + the full SQL file. The
rest of the storage API (`save_idea`, `save_draft`, `save_visual`, etc.)
keeps the same surface.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "reno.sqlite"

DDL = """
create table if not exists content_ideas (
    id text primary key,
    created_at text not null,
    pillar text not null,
    topic text not null,
    hook text not null,
    angle text,
    sources text not null default '[]',
    trend_score real,
    novelty_score real,
    status text not null default 'new',
    notes text
);

create table if not exists content_drafts (
    id text primary key,
    idea_id text,
    created_at text not null,
    platform text not null,
    format text not null,
    body text not null,
    body_meta text not null default '{}',
    cta text,
    visual_brief_id text,
    status text not null default 'draft',
    approved_by text,
    approved_at text,
    scheduled_for text,
    posted_at text,
    external_post_id text,
    external_url text
);

create table if not exists visual_briefs (
    id text primary key,
    created_at text not null,
    kind text not null,
    prompt text not null,
    notes text,
    asset_url text
);

create table if not exists analytics_snapshots (
    id text primary key,
    draft_id text not null,
    captured_at text not null,
    impressions integer default 0,
    likes integer default 0,
    comments integer default 0,
    shares integer default 0,
    saves integer default 0,
    profile_visits integer default 0,
    follows integer default 0,
    link_clicks integer default 0,
    raw text
);

create table if not exists agent_runs (
    id text primary key,
    started_at text not null,
    finished_at text,
    agent text not null,
    input_meta text,
    output_meta text,
    tokens_in integer,
    tokens_out integer,
    cost_cents integer,
    error text,
    status text not null default 'running'
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id() -> str:
    return str(uuid.uuid4())


@contextmanager
def _conn():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _conn() as c:
        c.executescript(DDL)


def save_idea(idea: dict) -> str:
    init_db()
    idea_id = _new_id()
    with _conn() as c:
        c.execute(
            """insert into content_ideas
               (id, created_at, pillar, topic, hook, angle, sources, trend_score, status)
               values (?, ?, ?, ?, ?, ?, ?, ?, 'new')""",
            (
                idea_id,
                _now_iso(),
                idea.get("pillar", ""),
                idea.get("topic", ""),
                idea.get("hook", ""),
                idea.get("angle"),
                json.dumps(idea.get("sources", [])),
                float(idea.get("trend_score") or 0.0),
            ),
        )
    return idea_id


def save_draft(draft: dict, idea_id: Optional[str] = None) -> str:
    init_db()
    draft_id = _new_id()
    with _conn() as c:
        c.execute(
            """insert into content_drafts
               (id, idea_id, created_at, platform, format, body, body_meta, cta, status)
               values (?, ?, ?, ?, ?, ?, ?, ?, 'draft')""",
            (
                draft_id,
                idea_id,
                _now_iso(),
                draft.get("platform", ""),
                draft.get("format", ""),
                draft.get("body", ""),
                json.dumps(draft.get("meta", {})),
                draft.get("cta"),
            ),
        )
    return draft_id


def save_visual(brief: dict) -> str:
    init_db()
    bid = _new_id()
    with _conn() as c:
        c.execute(
            """insert into visual_briefs (id, created_at, kind, prompt, notes)
               values (?, ?, ?, ?, ?)""",
            (
                bid,
                _now_iso(),
                brief.get("kind", "image"),
                brief.get("prompt", ""),
                brief.get("notes"),
            ),
        )
    return bid


def link_visual_to_draft(draft_id: str, visual_id: str) -> None:
    init_db()
    with _conn() as c:
        c.execute(
            "update content_drafts set visual_brief_id = ? where id = ?",
            (visual_id, draft_id),
        )


def start_run(agent: str, input_meta: dict) -> str:
    init_db()
    rid = _new_id()
    with _conn() as c:
        c.execute(
            """insert into agent_runs (id, started_at, agent, input_meta, status)
               values (?, ?, ?, ?, 'running')""",
            (rid, _now_iso(), agent, json.dumps(input_meta)),
        )
    return rid


def finish_run(
    run_id: str,
    *,
    output_meta: dict,
    tokens_in: int,
    tokens_out: int,
    error: Optional[str] = None,
) -> None:
    with _conn() as c:
        c.execute(
            """update agent_runs
               set finished_at = ?, output_meta = ?, tokens_in = ?, tokens_out = ?,
                   error = ?, status = ?
               where id = ?""",
            (
                _now_iso(),
                json.dumps(output_meta),
                tokens_in,
                tokens_out,
                error,
                "error" if error else "success",
                run_id,
            ),
        )


def recent_topics(days: int = 30) -> list[str]:
    init_db()
    with _conn() as c:
        rows = c.execute(
            "select topic from content_ideas where created_at > datetime('now', ?) order by created_at desc",
            (f"-{days} days",),
        ).fetchall()
    return [r["topic"] for r in rows]


def write_run_artifacts(run_dir: Path, name: str, payload: Any) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return path


def today_run_dir() -> Path:
    today = datetime.now().strftime("%Y-%m-%d")
    p = DATA_DIR / today
    p.mkdir(parents=True, exist_ok=True)
    return p

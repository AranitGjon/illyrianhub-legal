"""SQLite layer for the dashboard.

One table: `images`. Rows are created when an image lands in
/outputs/pending and updated when the human approves/rejects.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"


def db_path() -> Path:
    with SETTINGS_PATH.open("r", encoding="utf-8") as f:
        settings = json.load(f)
    return ROOT / settings["paths"]["db"]


SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_path TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending','approved','rejected')),
    category TEXT,
    prompt TEXT,
    negative_prompt TEXT,
    caption TEXT,
    model_settings TEXT,
    detector_scores TEXT,
    rejection_reasons TEXT,
    created_at TEXT NOT NULL,
    approved_at TEXT,
    rejected_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_images_status ON images(status);
CREATE INDEX IF NOT EXISTS idx_images_category ON images(category);
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def insert_pending(record: dict[str, Any]) -> int:
    with connect() as conn:
        cur = conn.execute(
            """INSERT OR IGNORE INTO images
               (image_path, status, category, prompt, negative_prompt,
                model_settings, detector_scores, rejection_reasons, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record["image_path"],
                record.get("status", "pending"),
                record.get("category"),
                record.get("prompt"),
                record.get("negative_prompt"),
                json.dumps(record.get("model_settings") or {}),
                json.dumps(record.get("detector_scores") or {}),
                json.dumps(record.get("rejection_reasons") or []),
                record["created_at"],
            ),
        )
        return cur.lastrowid or 0


def set_status(image_path: str, status: str, when: str, caption: str | None = None) -> None:
    field = "approved_at" if status == "approved" else "rejected_at"
    with connect() as conn:
        conn.execute(
            f"UPDATE images SET status = ?, {field} = ?, caption = COALESCE(?, caption) "
            "WHERE image_path = ?",
            (status, when, caption, image_path),
        )


def list_images(status: str | None = None) -> list[dict[str, Any]]:
    with connect() as conn:
        if status:
            cur = conn.execute(
                "SELECT * FROM images WHERE status = ? ORDER BY created_at DESC",
                (status,),
            )
        else:
            cur = conn.execute("SELECT * FROM images ORDER BY created_at DESC")
        return [dict(r) for r in cur.fetchall()]


def delete_image(image_path: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM images WHERE image_path = ?", (image_path,))

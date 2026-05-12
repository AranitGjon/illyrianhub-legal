"""Export approved images for downstream use.

Bundles everything in /outputs/approved into a timestamped folder (or zip)
along with a manifest CSV and the captions/categories from the SQLite log.

Usage:
    python -m scripts.export --out exports/
    python -m scripts.export --out exports/ --zip
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"


def _settings() -> dict:
    with SETTINGS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def export(out_dir: Path, zip_it: bool = False) -> Path:
    settings = _settings()
    approved_dir = ROOT / settings["paths"]["outputs_approved"]
    db_path = ROOT / settings["paths"]["db"]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    target = out_dir / f"approved_{stamp}"
    target.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT image_path, category, prompt, caption, approved_at "
            "FROM images WHERE status = 'approved'"
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()

    images_dir = target / "images"
    images_dir.mkdir(exist_ok=True)
    for img in approved_dir.glob("*"):
        if img.is_file():
            shutil.copy2(img, images_dir / img.name)

    manifest = target / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["image_file", "category", "prompt", "caption", "approved_at"],
        )
        writer.writeheader()
        if rows:
            for r in rows:
                writer.writerow(
                    {
                        "image_file": Path(r["image_path"]).name,
                        "category": r["category"] or "",
                        "prompt": r["prompt"] or "",
                        "caption": r["caption"] or "",
                        "approved_at": r["approved_at"] or "",
                    }
                )
        else:
            for img in sorted(images_dir.iterdir()):
                writer.writerow(
                    {"image_file": img.name, "category": "", "prompt": "", "caption": "", "approved_at": ""}
                )

    if zip_it:
        zip_path = target.with_suffix(".zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for path in target.rglob("*"):
                if path.is_file():
                    zf.write(path, path.relative_to(target))
        shutil.rmtree(target)
        return zip_path
    return target


def _cli() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--zip", action="store_true")
    args = p.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = export(out_dir, zip_it=args.zip)
    print(f"Exported -> {result}")


if __name__ == "__main__":
    _cli()

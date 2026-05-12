"""Approval dashboard (Flask).

A small local web app that lets the human reviewer:
- See every image in /outputs/pending
- View the prompt + detector scores + rejection reasons
- Approve, reject, or delete an image
- Set/change the category and caption
- Trigger an export of all approved images

Run with:
    python -m dashboard.app
Then open http://127.0.0.1:5050
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, abort, jsonify, redirect, render_template, request, send_from_directory, url_for

from scripts import caption_generator, db, export as export_mod  # noqa: E402

SETTINGS_PATH = ROOT / "config" / "settings.json"


def _settings() -> dict:
    with SETTINGS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


app = Flask(__name__, template_folder="templates", static_folder="static")


@app.route("/")
def index():
    settings = _settings()
    if settings.get("auto_post_enabled"):
        # Hard fail-safe: the dashboard should never run with auto-post on.
        abort(500, "auto_post_enabled is true; refusing to start dashboard.")
    pending = db.list_images("pending")
    approved = db.list_images("approved")
    rejected = db.list_images("rejected")
    return render_template(
        "index.html",
        pending=pending,
        approved=approved,
        rejected=rejected,
        persona=settings["active_persona"],
    )


@app.route("/image/<path:relpath>")
def image(relpath: str):
    # Serve any file under outputs/ so the dashboard can show pending/approved/rejected.
    full = (ROOT / "outputs" / relpath).resolve()
    outputs_root = (ROOT / "outputs").resolve()
    if not str(full).startswith(str(outputs_root)):
        abort(404)
    return send_from_directory(full.parent, full.name)


@app.post("/approve")
def approve():
    image_path = request.form["image_path"]
    caption = request.form.get("caption") or None
    category = request.form.get("category") or None
    src = Path(image_path)
    if not src.exists():
        abort(404)
    dst = ROOT / "outputs" / "approved" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), dst)
    db.set_status(image_path, "approved", datetime.now(timezone.utc).isoformat(), caption)
    if category:
        with db.connect() as conn:
            conn.execute("UPDATE images SET category = ? WHERE image_path = ?", (category, image_path))
            conn.execute("UPDATE images SET image_path = ? WHERE image_path = ?", (str(dst), image_path))
    return redirect(url_for("index"))


@app.post("/reject")
def reject():
    image_path = request.form["image_path"]
    reason = request.form.get("reason") or "manual reject"
    src = Path(image_path)
    if not src.exists():
        abort(404)
    dst = ROOT / "outputs" / "rejected" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), dst)
    db.set_status(image_path, "rejected", datetime.now(timezone.utc).isoformat())
    with db.connect() as conn:
        conn.execute(
            "UPDATE images SET rejection_reasons = ?, image_path = ? WHERE image_path = ?",
            (json.dumps([reason]), str(dst), image_path),
        )
    return redirect(url_for("index"))


@app.post("/delete")
def delete():
    image_path = request.form["image_path"]
    p = Path(image_path)
    if p.exists():
        p.unlink()
    sidecar = p.with_suffix(".json")
    if sidecar.exists():
        sidecar.unlink()
    db.delete_image(image_path)
    return redirect(url_for("index"))


@app.post("/captions")
def captions():
    category = request.form.get("category", "luxury_apartment")
    count = int(request.form.get("count", 3))
    use_claude = request.form.get("use_claude") == "on"
    if use_claude:
        ideas = caption_generator.from_claude(category, count)
    else:
        ideas = caption_generator.from_templates(category, count)
    return jsonify({"captions": ideas})


@app.post("/export")
def export_route():
    out_dir = ROOT / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    result = export_mod.export(out_dir, zip_it=True)
    return jsonify({"export": str(result)})


if __name__ == "__main__":
    s = _settings()["dashboard"]
    app.run(host=s["host"], port=s["port"], debug=True)

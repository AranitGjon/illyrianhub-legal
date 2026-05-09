"""CLI entry point.

Examples:
    python -m src.cli daily
    python -m src.cli daily --dry-run
    python -m src.cli funnel --target landing_page
    python -m src.cli sales --mode comment_reply --in payload.json
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import agents, pipeline, storage


def cmd_daily(args: argparse.Namespace) -> int:
    result = pipeline.run_daily(dry_run=args.dry_run)
    print(json.dumps(result, indent=2))
    return 0 if result.get("status") == "ok" else 1


def cmd_funnel(args: argparse.Namespace) -> int:
    out, meta = agents.run_funnel(target=args.target)
    run_dir = storage.today_run_dir()
    storage.write_run_artifacts(run_dir, f"funnel_{args.target}", out)
    print(json.dumps(out, indent=2))
    return 0


def cmd_sales(args: argparse.Namespace) -> int:
    payload_path = Path(args.input)
    payload = json.loads(payload_path.read_text())
    out, meta = agents.run_sales(mode=args.mode, payload=payload)
    print(json.dumps(out, indent=2))
    return 0


def cmd_analytics(args: argparse.Namespace) -> int:
    posts_path = Path(args.posts) if args.posts else None
    funnel_path = Path(args.funnel) if args.funnel else None
    posts = json.loads(posts_path.read_text()) if posts_path and posts_path.exists() else []
    funnel = json.loads(funnel_path.read_text()) if funnel_path and funnel_path.exists() else {}
    out, meta = agents.run_analytics(posts=posts, funnel=funnel, window_days=args.window)
    run_dir = storage.today_run_dir()
    storage.write_run_artifacts(run_dir, "analytics", out)
    print(json.dumps(out, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="reno", description="Renovation Agent CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_daily = sub.add_parser("daily", help="Run the full daily pipeline")
    p_daily.add_argument("--dry-run", action="store_true",
                         help="Don't persist to SQLite; just write JSON artifacts")
    p_daily.set_defaults(func=cmd_daily)

    p_funnel = sub.add_parser("funnel", help="Generate or revise a funnel asset")
    p_funnel.add_argument("--target", required=True,
                          help="landing_page | lead_magnet | email_1..5 | "
                               "product_<sku> | bid_review_intake")
    p_funnel.set_defaults(func=cmd_funnel)

    p_sales = sub.add_parser("sales", help="Run the sales agent on a saved payload")
    p_sales.add_argument("--mode", required=True,
                         choices=["comment_reply", "dm_reply", "lead_qualification",
                                  "bid_review_draft"])
    p_sales.add_argument("--in", dest="input", required=True,
                         help="Path to a JSON file with the payload")
    p_sales.set_defaults(func=cmd_sales)

    p_an = sub.add_parser("analytics", help="Run the analytics agent")
    p_an.add_argument("--posts", help="Path to posts JSON")
    p_an.add_argument("--funnel", help="Path to funnel JSON")
    p_an.add_argument("--window", type=int, default=14)
    p_an.set_defaults(func=cmd_analytics)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

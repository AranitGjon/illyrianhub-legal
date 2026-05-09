"""Auto-poster.

Pushes a finished draft to a scheduling provider. The default is
Typefully (X / threads via API). Buffer and Publer also supported via
the same dispatch — set POSTING_PROVIDER in env.

The auto-post path is gated by:
- env POST_AUTOMATICALLY=1 (off by default; set to 1 for full automation)
- writing agent's `ship_decision == "ship"`
- writing agent's `confidence >= POST_CONFIDENCE_THRESHOLD` (default 0.85)

If any of those fails, the draft stays in the SQLite store and the
daily summary surfaces it. Nothing posts without crossing all three.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

import urllib.request
import urllib.error
import json

log = logging.getLogger("reno.posting")

POSTING_PROVIDER = os.getenv("POSTING_PROVIDER", "typefully").lower()
POST_AUTOMATICALLY = os.getenv("POST_AUTOMATICALLY", "0") == "1"
POST_CONFIDENCE_THRESHOLD = float(os.getenv("POST_CONFIDENCE_THRESHOLD", "0.85"))


class PostingError(RuntimeError):
    pass


def should_auto_post(draft: dict) -> tuple[bool, str]:
    """Decide if a draft is auto-postable. Returns (ok, reason)."""
    if not POST_AUTOMATICALLY:
        return False, "POST_AUTOMATICALLY=0"
    if draft.get("ship_decision") != "ship":
        return False, f"ship_decision={draft.get('ship_decision')!r}"
    confidence = float(draft.get("confidence") or 0)
    if confidence < POST_CONFIDENCE_THRESHOLD:
        return False, f"confidence={confidence} < {POST_CONFIDENCE_THRESHOLD}"
    sc = draft.get("self_check") or {}
    for k, v in sc.items():
        if v is False:
            return False, f"self_check.{k}=false"
    return True, "ok"


def _http_post_json(url: str, headers: dict, payload: dict, timeout: int = 30) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise PostingError(f"{url} -> HTTP {e.code}: {e.read().decode(errors='replace')[:300]}") from e
    except urllib.error.URLError as e:
        raise PostingError(f"{url} -> network error: {e}") from e


def _post_typefully(draft: dict) -> dict:
    api_key = os.getenv("TYPEFULLY_API_KEY")
    if not api_key:
        raise PostingError("TYPEFULLY_API_KEY not set")
    payload = {"content": draft.get("body", ""), "share": True, "auto_retweet_enabled": False}
    if draft.get("format") == "thread":
        payload["threadify"] = True
    headers = {
        "X-API-KEY": api_key,
        "Content-Type": "application/json",
    }
    return _http_post_json("https://api.typefully.com/v1/drafts/", headers, payload)


def _post_buffer(draft: dict) -> dict:
    token = os.getenv("BUFFER_ACCESS_TOKEN")
    profile_ids = os.getenv("BUFFER_PROFILE_IDS", "").split(",")
    if not token or not profile_ids[0]:
        raise PostingError("BUFFER_ACCESS_TOKEN or BUFFER_PROFILE_IDS not set")
    payload = {
        "text": draft.get("body", ""),
        "profile_ids[]": profile_ids,
        "now": True,
        "access_token": token,
    }
    return _http_post_json("https://api.bufferapp.com/1/updates/create.json",
                           {"Content-Type": "application/x-www-form-urlencoded"},
                           payload)


def _post_publer(draft: dict) -> dict:
    api_key = os.getenv("PUBLER_API_KEY")
    workspace_id = os.getenv("PUBLER_WORKSPACE_ID")
    if not api_key or not workspace_id:
        raise PostingError("PUBLER_API_KEY or PUBLER_WORKSPACE_ID not set")
    payload = {
        "posts": [{
            "text": draft.get("body", ""),
            "networks": ["twitter"],
            "scheduled_at": None,
            "publish_now": True,
        }]
    }
    headers = {
        "Authorization": f"Bearer-API {api_key}",
        "Publer-Workspace-Id": workspace_id,
        "Content-Type": "application/json",
    }
    return _http_post_json("https://app.publer.io/api/v1/posts/schedule",
                           headers, payload)


def auto_post(draft: dict) -> dict:
    """Push a draft to the configured provider. Raises PostingError on failure."""
    ok, reason = should_auto_post(draft)
    if not ok:
        log.info("skipping auto-post: %s", reason)
        return {"posted": False, "reason": reason}

    log.info("auto-posting via %s (platform=%s, format=%s)",
             POSTING_PROVIDER, draft.get("platform"), draft.get("format"))
    if POSTING_PROVIDER == "typefully":
        result = _post_typefully(draft)
    elif POSTING_PROVIDER == "buffer":
        result = _post_buffer(draft)
    elif POSTING_PROVIDER == "publer":
        result = _post_publer(draft)
    else:
        raise PostingError(f"unknown POSTING_PROVIDER={POSTING_PROVIDER!r}")
    return {"posted": True, "provider": POSTING_PROVIDER, "response": result}

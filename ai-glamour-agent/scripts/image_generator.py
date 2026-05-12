"""Image generation connector.

Provider-agnostic wrapper so the rest of the pipeline can call
`generate_image(prompt, ...)` without caring which backend is wired up.

Three backends are scaffolded:

- automatic1111 / SD WebUI: POST to /sdapi/v1/txt2img on a local server
- comfyui: enqueue a workflow JSON via /prompt
- replicate: HTTPS call (placeholder; requires REPLICATE_API_TOKEN)

The connector ALWAYS writes results to /outputs/pending/. They never go
straight to /approved — that's the dashboard's job after compliance +
human review.
"""

from __future__ import annotations

import base64
import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "config" / "settings.json"


@dataclass
class GenerationResult:
    image_path: Path
    seed: int | None
    provider: str
    model: str
    raw_response_path: Path | None
    created_at: str


def _load_settings() -> dict[str, Any]:
    with SETTINGS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _new_output_path(prefix: str = "alessia") -> Path:
    pending = ROOT / "outputs" / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    uid = uuid.uuid4().hex[:8]
    return pending / f"{prefix}_{stamp}_{uid}.png"


# ---------- providers ----------

def _generate_automatic1111(
    prompt: str,
    negative_prompt: str,
    settings: dict[str, Any],
    reference_image_b64: str | None = None,
) -> GenerationResult:
    import requests  # imported lazily so the package isn't required for unit tests

    cfg = settings["image_generation"]
    payload: dict[str, Any] = {
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "steps": cfg["default_steps"],
        "cfg_scale": cfg["default_cfg"],
        "width": cfg["default_size"][0],
        "height": cfg["default_size"][1],
        "sampler_name": "DPM++ 2M Karras",
        "seed": cfg.get("seed_lock") or -1,
    }
    if reference_image_b64 and cfg.get("ip_adapter_enabled"):
        payload["alwayson_scripts"] = {
            "ControlNet": {
                "args": [
                    {
                        "input_image": reference_image_b64,
                        "module": "ip-adapter_face_id_plus",
                        "model": "ip-adapter-faceid-plus_sd15",
                        "weight": cfg.get("reference_strength", 0.65),
                    }
                ]
            }
        }
    base = os.environ.get("SD_WEBUI_URL", "http://127.0.0.1:7860")
    r = requests.post(f"{base}/sdapi/v1/txt2img", json=payload, timeout=600)
    r.raise_for_status()
    data = r.json()
    if not data.get("images"):
        raise RuntimeError("Automatic1111 returned no images")
    out_path = _new_output_path()
    out_path.write_bytes(base64.b64decode(data["images"][0]))

    raw_path = out_path.with_suffix(".json")
    raw_path.write_text(json.dumps(data.get("info", {}), indent=2), encoding="utf-8")

    info = data.get("info")
    seed = None
    if isinstance(info, str):
        try:
            seed = json.loads(info).get("seed")
        except Exception:
            seed = None

    return GenerationResult(
        image_path=out_path,
        seed=seed,
        provider="automatic1111",
        model=cfg["default_model"],
        raw_response_path=raw_path,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def _generate_comfyui(*_args: Any, **_kw: Any) -> GenerationResult:
    raise NotImplementedError(
        "ComfyUI backend not wired yet. Export your workflow JSON and POST to /prompt."
    )


def _generate_replicate(*_args: Any, **_kw: Any) -> GenerationResult:
    raise NotImplementedError(
        "Replicate backend not wired yet. Add REPLICATE_API_TOKEN and replicate-python."
    )


def _generate_stub(prompt: str, negative_prompt: str, settings: dict[str, Any]) -> GenerationResult:
    """No-network fallback so the pipeline can be tested end-to-end.

    Writes a 1x1 transparent PNG plus the prompt JSON next to it. Replace
    with a real backend before generating production assets.
    """
    out_path = _new_output_path(prefix="stub")
    transparent_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
    )
    out_path.write_bytes(transparent_png)
    raw = out_path.with_suffix(".json")
    raw.write_text(
        json.dumps({"prompt": prompt, "negative_prompt": negative_prompt}, indent=2),
        encoding="utf-8",
    )
    return GenerationResult(
        image_path=out_path,
        seed=None,
        provider="stub",
        model="stub",
        raw_response_path=raw,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


# ---------- public entry ----------

def generate_image(
    prompt: str,
    negative_prompt: str,
    reference_image_b64: str | None = None,
    provider: str | None = None,
) -> GenerationResult:
    settings = _load_settings()
    provider = provider or settings["image_generation"]["provider"]

    if provider in ("stable_diffusion_local", "automatic1111"):
        return _generate_automatic1111(prompt, negative_prompt, settings, reference_image_b64)
    if provider == "comfyui":
        return _generate_comfyui(prompt, negative_prompt, settings, reference_image_b64)
    if provider == "replicate":
        return _generate_replicate(prompt, negative_prompt, settings, reference_image_b64)
    if provider == "stub":
        return _generate_stub(prompt, negative_prompt, settings)
    raise ValueError(f"Unknown provider: {provider}")


def _cli() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", required=True)
    p.add_argument("--negative-prompt", default="")
    p.add_argument("--provider", default=None)
    args = p.parse_args()
    res = generate_image(args.prompt, args.negative_prompt, provider=args.provider)
    print(json.dumps({
        "image_path": str(res.image_path),
        "provider": res.provider,
        "model": res.model,
        "seed": res.seed,
        "created_at": res.created_at,
    }, indent=2))


if __name__ == "__main__":
    _cli()

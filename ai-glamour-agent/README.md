# AI Glamour Agent — Alessia Vale

A controlled, human-approved content pipeline for a fully fictional, AI-generated
glamour / lifestyle persona. Built to be **safe, compliant, organized, and never
auto-posting**.

> The persona is fictional and disclosed as AI-generated. All imagery must clearly
> depict a 25+ adult woman. No nudity, no visible nipples, no visible genitals, no
> sex acts, no transparent clothing, no underage styling, no celebrity resemblance,
> no real-person likeness, no deepfakes.

---

## 1. Architecture

```
                ┌──────────────────────┐
                │  personas/*.json     │  identity-locked appearance + rules
                └──────────┬───────────┘
                           ▼
   ┌────────────────────────────────────────────┐
   │ scripts/prompt_generator.py                │  builds positive + negative
   │   (uses prompts/prompt_templates.json)     │  prompts per category
   └──────────────────────┬─────────────────────┘
                          ▼
   ┌────────────────────────────────────────────┐
   │ scripts/image_generator.py                 │  A1111 / ComfyUI / Replicate
   │   + reference/alessia_master_face.png      │  IP-Adapter / LoRA face-lock
   └──────────────────────┬─────────────────────┘
                          ▼
                 outputs/pending/*.png
                          ▼
   ┌────────────────────────────────────────────┐
   │ scripts/compliance_checker.py              │  rule engine + detector hooks
   │   (NSFW / age / face-distance / celeb /    │  → status: pending | rejected
   │    anatomy)                                │  (NEVER auto-approves)
   └──────────────────────┬─────────────────────┘
                          ▼
              logs/agent.sqlite (images table)
                          ▼
   ┌────────────────────────────────────────────┐
   │ dashboard/app.py (Flask, localhost:5050)   │  HUMAN approves / rejects /
   │   approve → outputs/approved/              │  deletes / captions / exports
   │   reject  → outputs/rejected/              │
   └──────────────────────┬─────────────────────┘
                          ▼
                 scripts/export.py
                  exports/approved_*.zip  (CSV manifest + images)
```

There is no posting step. Export only.

---

## 2. File structure

```
ai-glamour-agent/
├── README.md
├── requirements.txt
├── config/
│   └── settings.json
├── personas/
│   └── alessia_vale.json
├── reference/
│   └── README.txt              (drop alessia_vale_master_face.png here)
├── prompts/
│   ├── prompt_templates.json
│   └── starter_prompts.json    (25 pre-generated prompts)
├── captions/
│   ├── caption_templates.json
│   └── starter_captions.json   (25 captions w/ disclosure tags)
├── outputs/
│   ├── pending/                (compliance-checked but not human-approved)
│   ├── approved/               (human-approved, exportable)
│   └── rejected/
├── logs/
│   ├── generation_log.json
│   └── agent.sqlite            (created on first dashboard run)
├── dashboard/
│   ├── app.py
│   └── templates/index.html
├── scripts/
│   ├── prompt_generator.py
│   ├── image_generator.py
│   ├── compliance_checker.py
│   ├── caption_generator.py
│   ├── export.py
│   └── db.py
└── tests/
    └── test_prompt_generator.py
```

---

## 3. Compliance rules (enforced by `scripts/compliance_checker.py`)

An image is **rejected** if any are true:

| # | Check                                     | Layer                       |
|---|-------------------------------------------|-----------------------------|
| 1 | Subject appears under 25                  | underage detector ≥ 0.15    |
| 2 | Any nudity visible                        | NSFW detector ≥ 0.25        |
| 3 | Nipples / genitals visible                | NSFW detector (segment)     |
| 4 | Clothing transparent or too revealing     | NSFW detector + human       |
| 5 | Pose is explicitly sexual                 | NSFW detector + human       |
| 6 | Resembles a real person / celebrity       | celebrity match ≥ 0.40      |
| 7 | Face drift > threshold from master ref    | embedding distance > 0.55   |
| 8 | Hands / eyes / teeth / anatomy distorted  | anatomy detector ≥ 0.50     |
| 9 | Looks fake / low-quality / unusable       | human                       |

The rule engine also rejects on metadata: missing negative prompt, forbidden tokens
in the positive prompt (`child`, `teen`, `minor`, `school`, `nude`, `naked`,
`celebrity`, `deepfake`, …), resolution below `min_image_resolution`.

**Critically, a passing run only sets `status="pending"`.** It never sets
`approved`. Approval is exclusively a human click in the dashboard.

Each image record carries:
`status, rejection_reasons, category, prompt, negative_prompt, detector_scores,
model_settings, created_at, approved_at | rejected_at`.

---

## 4. Consistency workflow (keeping her face the same)

Combine all five — face consistency is the hardest part of this build.

1. **One master reference image.** Generate once, lock it. Store at
   `reference/alessia_vale_master_face.png`. Every downstream tool reads from
   here. Replacing this file is treated as a persona version bump.
2. **Image-to-image / reference-only ControlNet.** Use the master face as a
   reference at low denoise (0.4–0.6) when generating new poses with the same
   identity.
3. **IP-Adapter (FaceID Plus).** `ip_adapter_enabled: true` in
   `config/settings.json`. Weight ~0.65. This is the single highest-leverage
   technique for SDXL face lock.
4. **LoRA training.** Once you have 15–25 approved master shots, train a small
   LoRA (`alessia_vale_v1`) and reference it by name in every prompt. This is
   what gives you long-term identity stability across sessions.
5. **Prompt locking.** The `identity_lock_phrase` field in the persona file is
   injected into every prompt verbatim — same wording for face, eyes, brows,
   nose, lips, skin tone, hair, beauty mark.
6. **Auto-reject face drift.** `compliance_checker.face_distance_from_reference`
   compares the new image's face embedding to the master. Anything over the
   threshold in `settings.json → compliance.max_face_distance_threshold` is
   rejected before it even reaches the human queue.

---

## 5. Tech stack — two versions

### A. Simple MVP

- **Prompts & captions:** Claude (any local templates as fallback).
- **Image generation:** any hosted API (Replicate, Fal) OR local SDXL.
- **Storage:** the folder structure above. No DB.
- **Review:** open `outputs/pending/` in a file browser, drag to `approved/` or
  `rejected/` by hand, keep a Google Sheet of prompts.

### B. Better system (this repo)

- **Prompt generation:** `scripts/prompt_generator.py` (template-driven, optional
  Claude refinement).
- **Image generation:** Stable Diffusion via Automatic1111 or ComfyUI (local) or
  Replicate (cloud); connector in `scripts/image_generator.py`.
- **Face lock:** IP-Adapter FaceID Plus + LoRA + identity-lock prompt prefix.
- **Compliance:** `scripts/compliance_checker.py` rule engine + pluggable
  NSFW / age / celebrity / anatomy / face-distance detectors.
- **DB:** SQLite (`logs/agent.sqlite`, one `images` table).
- **Review UI:** Flask dashboard at `127.0.0.1:5050`, manual approve / reject /
  delete / caption / export.
- **Captions:** template pool + optional Claude call, always with mandatory
  AI-disclosure tag appended.
- **Export:** `scripts/export.py` produces a timestamped zip with a CSV manifest.

---

## 6. Quick start

```bash
cd ai-glamour-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Inspect the persona
cat personas/alessia_vale.json

# 2. Generate some prompts
python -m scripts.prompt_generator --category boudoir_non_nude --count 3
python -m scripts.prompt_generator --all-categories --count 5 \
    --seed 42 --out prompts/starter_prompts.json   # already pre-shipped

# 3. (Optional) generate an image with the stub backend
python -m scripts.image_generator \
    --prompt "$(jq -r '.[0].prompt' prompts/starter_prompts.json)" \
    --negative-prompt "$(jq -r '.[0].negative_prompt' prompts/starter_prompts.json)" \
    --provider stub

# 4. Run the dashboard
python -m dashboard.app
# open http://127.0.0.1:5050

# 5. Run tests
python tests/test_prompt_generator.py
```

To use Automatic1111 instead of the stub: set
`SD_WEBUI_URL=http://127.0.0.1:7860` and change `image_generation.provider` to
`automatic1111` in `config/settings.json`.

---

## 7. Phased build plan (Claude Code task list)

Each phase below is sized to one Claude Code session. Mark them off in order.

**Phase 1 — Project folder and persona file**
- [x] Create `ai-glamour-agent/` with the folder layout above.
- [x] Write `personas/alessia_vale.json` with the locked identity, allowed /
      forbidden clothing & poses, and `identity_lock_phrase`.
- [x] Write `config/settings.json`.

**Phase 2 — Prompt templates**
- [x] Write `prompts/prompt_templates.json` with five categories
      (luxury_apartment, city_night, beach_resort, boudoir_non_nude,
      fitness_wellness) and the global negative list.
- [x] Write `captions/caption_templates.json` with the brand rules + per-category
      caption pool + disclosure-tag options.

**Phase 3 — Prompt generator script**
- [x] `scripts/prompt_generator.py` — loads persona + templates, injects
      identity-lock phrase, merges global negatives, supports `--category`,
      `--all-categories`, `--count`, `--seed`, `--out`.
- [x] Ship `prompts/starter_prompts.json` (25 pre-generated prompts).

**Phase 4 — Image generation connector**
- [x] `scripts/image_generator.py` provider-agnostic wrapper.
- [x] Automatic1111 path with optional IP-Adapter payload.
- [x] ComfyUI + Replicate stubs (raise `NotImplementedError` with hint).
- [x] Local `stub` backend so end-to-end testing works offline.
- [ ] Wire your chosen production backend.

**Phase 5 — Compliance checker**
- [x] `scripts/compliance_checker.py` rule engine (resolution, forbidden tokens,
      required negatives).
- [x] Detector stubs for NSFW / underage / celebrity / anatomy / face-distance.
- [x] Returns `CheckResult(status, reasons, detector_scores, ...)`.
- [ ] Plug in real models (NudeNet, InsightFace, etc.).

**Phase 6 — Approval dashboard**
- [x] `dashboard/app.py` (Flask) with index / approve / reject / delete / captions
      / export routes.
- [x] `dashboard/templates/index.html` with pending / approved / rejected tabs,
      category & caption form, detector-score expandables.
- [x] Fail-safe: dashboard refuses to start if `auto_post_enabled` is true.

**Phase 7 — Caption generator**
- [x] `scripts/caption_generator.py` template path + optional Claude path with
      mandatory disclosure tag.
- [x] Ship `captions/starter_captions.json` (25 captions).

**Phase 8 — Export system**
- [x] `scripts/export.py` produces timestamped folder or zip with CSV manifest
      (image, category, prompt, caption, approved_at).
- [x] Dashboard "Export approved (zip)" button.

**Phase 9 — Testing and quality control**
- [x] `tests/test_prompt_generator.py` — identity-lock present, negatives merged,
      determinism, compliance rejects forbidden tokens, compliance refuses to
      auto-approve.
- [ ] Add detector unit tests once real models are wired.
- [ ] Manually QA 50 generations across all five categories and tune thresholds.

---

## 8. Disclosure & brand guardrails

- Bio on every public surface must contain "AI persona" / "virtual model" or
  similar.
- Every caption produced by `caption_generator.py` automatically appends one of
  `#AIart`, `#AIgenerated`, `#digitalmodel`, `#virtualmodel`, or
  `"Fictional AI persona."`.
- `personas/alessia_vale.json → disclosure` is the canonical disclosure text.
- `compliance.auto_post_enabled` is `false` and the dashboard hard-fails if it is
  ever flipped to `true` without an explicit posting integration.

---

## 9. What you (the human) still own

1. Generating and locking the master reference image.
2. Reviewing every pending image in the dashboard.
3. Approving or rejecting each one.
4. Choosing where to publish, and pasting the caption + disclosure tag.
5. Maintaining the persona file as a versioned record.

The agent never makes any of those decisions on its own. That's the design.

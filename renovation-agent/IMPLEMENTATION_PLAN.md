# Implementation Plan

Goal: a fully-automated AI media + funnel business in the **NYC/NJ
renovation cost reality** niche under the brand **RenoReceipts**.
Revenue ladder: $500 first revenue → $2,000/mo → $5,000/mo combined.

The plan is organised in revenue gates. Don't expand the next phase
until the current one has produced results.

---

## Phase 0 — Foundation (this branch)

Already done:

- [x] Brand: RenoReceipts. Tagline: "We show you the math contractors
      don't put on the page."
- [x] Niche definition + brand voice (`config/`)
- [x] Database schema (`schema/schema.sql`)
- [x] Seven agent prompt templates with **auto-ship + auto-rewrite +
      auto-skip rules** baked in (`prompts/`)
- [x] Python pipeline with rewrite loop (`src/pipeline.py`)
- [x] Auto-poster (`src/posting.py`) — Typefully / Buffer / Publer
- [x] n8n workflow with three automated flows (daily content,
      bid-review sweep, replies sweep)
- [x] Live landing page at `/renovation/` with email capture
- [x] Lead magnet outline (NYC/NJ Renovation Cost Reality Checklist)
- [x] 5-email welcome sequence (agent-drafted, agent-sent)
- [x] 7 low-ticket digital product outlines
- [x] Mid-ticket bid-review intake spec, fully automated incl. refunds
- [x] Hard rules enforced as **agent self-rejection**, not human gates

**Acceptance:** `python -m src.cli daily` produces a `data/<date>/`
folder containing 20 ideas, ~5 X posts, 1 short script, and (weekly)
1 thread; with `POST_AUTOMATICALLY=1`, anything that passes
self-check ships to the configured scheduler.

---

## Phase 1 — Wire the keys, let it run (Week 1)

Goal: pipeline running daily on a server with `POST_AUTOMATICALLY=1`.
14 days of agent-driven posting before evaluating.

1. Brand handles
   - [ ] Create `@RenoReceipts` on X, TikTok, IG, YouTube. Same handle.
   - [ ] Bio: "We show you the math contractors don't put on the page.
         NYC/NJ scopes, bids, red flags. Free checklist below."
   - [ ] Profile pic: simple geometric mark (no face).
2. API keys (drop in `.env`)
   - [ ] `ANTHROPIC_API_KEY` (primary LLM)
   - [ ] `OPENAI_API_KEY` (fallback LLM)
   - [ ] `TYPEFULLY_API_KEY` (or `BUFFER_*` / `PUBLER_*`)
   - [ ] `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`
   - [ ] `BEEHIIV_API_KEY` + `BEEHIIV_PUBLICATION_ID`
3. Deploy the pipeline
   - [ ] Run on a small VPS (a $5 DigitalOcean droplet handles it),
         systemd unit + cron, or Render / Fly. Whatever's easiest.
   - [ ] Set `POST_AUTOMATICALLY=1` in the env file.
   - [ ] Import `automation/n8n_workflow.json` into your n8n instance,
         connect the credentials.
4. Watch the first 14 days
   - [ ] One Slack ping per day from the n8n heartbeat node tells
         you posted/shipped/skipped counts. That's the only "human in
         the loop" — and it's read-only.
   - [ ] Spot-check 3 random posts on X each evening. If anything
         crosses a hard rule, raise `POST_CONFIDENCE_THRESHOLD` from
         0.85 → 0.90 in the env, redeploy.
5. Decision gate
   - **Pass:** any single post crosses 5k impressions in 14 days →
     advance to Phase 2.
   - **Fail:** if engagement is flat, the *hook patterns* in
     `config/brand_voice.md` are wrong for this niche/audience.
     Update them, redeploy. Don't change the niche.

---

## Phase 2 — Lead magnet live, start collecting emails (Week 2–3)

Goal: **100 email subscribers** from the lead magnet.

1. Publish landing page
   - [ ] Deploy this repo (or just `/renovation/`) to Cloudflare Pages
         / Vercel / Netlify. Domain: `renoreceipts.com` or similar.
   - [ ] Verify form posts to your email provider.
2. Connect form to email provider
   - [ ] Beehiiv (recommended) or ConvertKit.
   - [ ] Replace `action="/api/subscribe"` in `renovation/index.html`
         with the provider's hosted form endpoint, OR write the small
         backend handler that proxies to the provider's API.
3. Build the lead magnet PDF
   - [ ] Run `python -m src.cli funnel --target lead_magnet` to
         regenerate the outline.
   - [ ] Lay out in Canva → export PDF → host on Drive.
   - [ ] Put the Drive link in Email 1 of the welcome sequence.
4. Wire the 5-email welcome sequence
   - [ ] Run `python -m src.cli funnel --target email_1` (and 2…5)
         to regenerate; paste each into your provider with the listed
         delays (0, 24h, 72h, 120h, 168h).
5. Drive traffic
   - [ ] Bio link → landing page on every profile.
   - [ ] Pinned post on each profile.
   - [ ] CTA in every thread + 1 of every 5 X posts.
6. Decision gate
   - **Pass:** 100+ subs and ≥25% open rate. Advance to Phase 3.
   - **Fail diagnosis:**
     - <2% click-through from posts → hook is wrong. Tighten
       `brand_voice.md`.
     - Click-through fine, signup rate <30% → landing page promise
       is wrong. Run `python -m src.cli funnel --target landing_page`
       and A/B the new copy.

---

## Phase 3 — First revenue from low-ticket products (Week 3–6)

Goal: **first $500** from digital products.

1. Pick the first product
   - [ ] Bathroom Renovation Scope of Work Template — $29.
2. Build it
   - [ ] Use `funnel/digital_products.md` Product 1 outline.
   - [ ] Google Docs → PDF + .docx + Notion duplicate link.
3. Sell it
   - [ ] Stripe Payment Link or Gumroad. Gumroad is faster.
   - [ ] Email 4 already pitches it — paste the link in.
   - [ ] Pin a sales post on each profile.
4. Build product 2 only after product 1 has 5 sales.
5. Decision gate
   - **Pass:** $500 collected. Advance to Phase 4.
   - **Fail:** if landing converts but product doesn't → offer is
     wrong (price, deliverable, trust). If email list doesn't
     convert → tighten Email 4.

---

## Phase 4 — Mid-ticket: paid bid reviews on autopilot (Week 6–10)

Goal: **$2,000/month** from bid reviews. ~10 reviews × $199 average.

1. Publish the bid-review intake
   - [ ] Build the form in Tally / Typeform per
         `funnel/bid_review_intake.md` schema.
   - [ ] Stripe Payment Link is the gate ($149 single, $299 compare).
2. Wire the auto-ship loop
   - [ ] n8n workflow's "Every 30m (bid reviews)" flow handles this
         end-to-end: agent drafts → self-checks → ships PDF or
         auto-refunds. Implement the `bid_reviews_sweep` CLI command
         in `src/cli.py` (skeleton in `automation/n8n_workflow.json`
         notes).
3. Promotion
   - [ ] Email 5 of the welcome sequence already pitches this.
   - [ ] 1 of every 7 X posts mentions it.
4. Watch the first 5 reviews
   - [ ] Read each one after it's shipped. If any cross a hard rule,
         raise `POST_CONFIDENCE_THRESHOLD` and tighten the relevant
         prompt section.
   - [ ] Auto-refunds are a feature. If the agent is refunding more
         than 30% of intakes, the prompt is too strict — soften it.
5. Decision gate
   - **Pass:** consistent $2k/mo for 2 months. Advance to Phase 5.

---

## Phase 5 — High-tier: sponsorships + partner referrals (ongoing)

Goal: **$5,000/mo combined** from sponsored content + referral fees.

1. Sponsorship inbound
   - [ ] Add a "sponsor inquiries" line to the bio.
   - [ ] When a brand DMs, the sales agent qualifies (relevance,
         budget, deliverable spec) and either drafts a yes/proposal
         or auto-declines.
   - [ ] Every sponsored post starts with "sponsored:" — enforced by
         the writing agent's hard rules.
2. Partner referrals
   - [ ] Create `config/partners.yaml` with vetted partner GCs by
         region (zip prefix → contractor email + license number).
   - [ ] Hot leads from the sales agent's `lead_qualification` mode
         trigger the funnel agent's `partner_referral_intro` email.
   - [ ] The intro email always includes the disclosure: "RenoReceipts
         doesn't perform construction. We collect a referral fee on
         closed projects from this partner."
3. Decision gate
   - **Pass:** $5k/mo combined. Now consider paid ads.

---

## Phase 6 — Scale (only after Phase 5 works)

- Paid ads (Meta + YouTube) on the proven hooks.
- Second niche channel (commercial renovation? landlord turnovers?).
- More partner GCs in more regions.

Don't start Phase 6 until Phase 5 has produced 2 months of $5k+.

---

## Standing rules

- **No human approval queue.** The agents grade themselves and the
  runtime obeys the grade. If a bad output ships, raise the threshold,
  tighten the prompt, redeploy. Don't add a manual review step — that
  defeats the point.
- **Hard rules in prompts, not in pipeline code.** Easier to tune.
- **The brand never claims to be the contractor.** Editorial only.
- **No specific reader pricing without a verified source.** Ranges
  with citations only.
- **No legal / code declarations.** Defer to filing pros + DOB.

---

## Cost ceiling

Until Phase 3 has produced revenue, monthly spend cap is **$80**:

- Anthropic API: ~$25/mo at Phase 1 volume (Opus for strategy/research,
  Sonnet for drafting)
- OpenAI API (fallback): ~$5/mo
- VPS for the pipeline + n8n: ~$10/mo
- Beehiiv free tier: $0 until 2,500 subs
- Gumroad: 10% of sales, no fixed cost
- Domain: ~$15/yr

If spend exceeds $80/mo before $500 revenue, lower the daily slot count
in `src/pipeline.py:slots_for_today()` and debug.

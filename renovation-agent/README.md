# RenoReceipts — Fully-Automated AI Media + Funnel Operator

A self-running content + funnel system for the **NYC/NJ renovation
cost reality** niche.

> RenoReceipts: we show you the math contractors don't put on the page.

Independent editorial brand. Faceless. Analyzes contractor estimates
and educates renovators. **Does not perform construction work and
does not represent any contractor.**

This system is fully automated. There is no human approval queue.
The agents grade their own output and the runtime ships everything
that clears the bar.

It runs:

1. Researches trending topics in the niche (daily)
2. Picks the best ideas and routes each to a platform + format
3. Writes the posts, threads, scripts, captions, and CTAs
4. Drafts the visuals / video prompts
5. Self-checks every draft, **rewrites once if borderline, skips if
   it can't pass**
6. **Auto-posts** approved drafts to the scheduler (Typefully /
   Buffer / Publer)
7. Pulls analytics back, learns what works, repeats winners
8. Captures emails on a lead magnet, **delivers digital products and
   bid reviews directly to customers**, and **auto-refunds** when the
   agent's confidence is below threshold

## What's in this repo

```
renovation-agent/
├── README.md                  this file
├── IMPLEMENTATION_PLAN.md     step-by-step build plan with revenue gates
├── config/
│   ├── niche.yaml             niche definition, audience, keywords
│   ├── brand_voice.md         voice, do/don't, example posts
│   └── monetization.md        offers, pricing ladder, auto-refund rule
├── schema/
│   └── schema.sql             Postgres / Supabase schema (10 tables)
├── prompts/
│   ├── research_agent.md      finds 20 ideas/day from trends + forums
│   ├── strategy_agent.md      picks winners, assigns platform + format
│   ├── writing_agent.md       drafts posts; auto-rewrite + auto-skip
│   ├── visual_agent.md        Sora / Runway / Canva / thumbnail prompts
│   ├── analytics_agent.md     reads metrics, recommends pivots
│   ├── funnel_agent.md        landing, emails, refund + partner intros
│   └── sales_agent.md         replies + lead qual + bid reviews,
│                              with auto-ship and auto-refund rules
├── src/
│   ├── llm.py                 Claude primary + OpenAI fallback wrapper
│   ├── agents.py              one function per agent
│   ├── pipeline.py            daily orchestrator with rewrite loop
│   ├── posting.py             auto-poster (Typefully / Buffer / Publer)
│   ├── storage.py             SQLite + JSON store
│   └── cli.py                 `python -m src.cli daily` entry point
├── automation/
│   └── n8n_workflow.json      three flows: daily content + bid
│                              review sweep + replies sweep
├── funnel/
│   ├── landing_page.html      copy reference (live page in /renovation/)
│   ├── lead_magnet_outline.md NYC/NJ Renovation Cost Reality Checklist
│   ├── digital_products.md    7 low-ticket products, $19–$79
│   ├── bid_review_intake.md   $149–$299, fully automated incl. refunds
│   └── email_sequence.md      5-email welcome, agent-generated + sent
├── data/                      generated content + SQLite live here
├── content_calendar.csv       planning template (also produced by pipeline)
├── requirements.txt
├── .env.example
└── .gitignore
```

The lead-magnet landing page is published at
[`/renovation/index.html`](../renovation/index.html).

## Quickstart

```bash
cd renovation-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # fill in keys (see below)
python -m src.cli daily    # research → strategy → writing → visual → post
```

## Auto-ship — how the gate actually works

Every agent grades its own output with a `confidence` (0.0–1.0) and a
`ship_decision` (`ship` | `rewrite_once` | `skip` /
`do_not_ship_auto_refund`). The runtime obeys those grades literally.

| Stage              | Auto-ship rule                                   |
| ------------------ | ------------------------------------------------ |
| Writing            | ship if `ship_decision==ship` AND every          |
|                    | self_check field is true AND confidence ≥ 0.85.  |
|                    | One rewrite if 0.65–0.85, otherwise skip.        |
| Visual             | always shipped — visual brief is paired with     |
|                    | the (already-passed) draft.                      |
| Comment / DM reply | ship at ≥ 0.85; below threshold, log and skip.   |
| Lead qualification | always sends an email; cold/warm/hot routes the  |
|                    | next action automatically.                       |
| Bid review         | ship the PDF at ≥ 0.85; below threshold, the     |
|                    | runtime issues a Stripe refund and the funnel    |
|                    | agent sends an apology email.                    |
| Sponsored post     | enforced "sponsored" disclosure in line 1 — fail |
|                    | this and the writing agent rewrites or skips.    |

The two thresholds you can tune:

- `POST_CONFIDENCE_THRESHOLD` (default 0.85) — gate for writing →
  posting and bid review → ship.
- `REWRITE_CONFIDENCE_FLOOR` (default 0.65) — below this, no rewrite,
  straight skip.

## Hard rules the agents enforce on themselves

These are **not** human approval gates. The agents reject their own
output if they cross them:

- **No specific dollar pricing for a reader's specific project.** Use
  ranges with sources. "Your bath will cost $X" is auto-rewritten or
  skipped.
- **No legal / code declarations.** Always defer to the homeowner's
  filing pro or local DOB / construction office.
- **No named contractor / company gets dunked on.** Anonymize.
- **Sponsored disclosure required** on any sponsored post — line 1.
- **RenoReceipts never claims to be the contractor.** Editorial brand.
  Doesn't perform construction. The funnel agent's partner-referral
  email always carries the "we don't perform construction" disclosure.

## What still needs you to do it

- **API keys.** `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
  `TYPEFULLY_API_KEY` (or Buffer / Publer), `STRIPE_SECRET_KEY`,
  `BEEHIIV_API_KEY` (or ConvertKit). Drop in `.env`.
- **Brand handles.** Create `@RenoReceipts` on X, TikTok, IG, YouTube.
  Same handle on all four.
- **Lead-magnet PDF.** Generate from `funnel/lead_magnet_outline.md`
  via Canva or Google Docs → PDF → host on Drive → put the link in
  Email 1 of the welcome sequence in your email provider.
- **Stripe Payment Links.** One for the bath scope template ($29),
  one for the bid review ($149), one for the comparison ($299).
  Drop the URLs into the funnel agent output overrides.
- **Domain.** Point a domain at `/renovation/index.html` (or this
  whole repo via Cloudflare Pages / Vercel / Netlify).

That's the whole list. Once those are filled, set
`POST_AUTOMATICALLY=1` and the cron in `automation/n8n_workflow.json`
runs the business.

## CLI

```bash
python -m src.cli daily                     # full pipeline
python -m src.cli daily --dry-run           # no SQLite writes, no posting
python -m src.cli funnel --target landing_page
python -m src.cli funnel --target email_4
python -m src.cli sales --mode comment_reply --in payload.json
python -m src.cli sales --mode bid_review_draft --in intake.json
python -m src.cli analytics --posts posts.json --funnel funnel.json
```

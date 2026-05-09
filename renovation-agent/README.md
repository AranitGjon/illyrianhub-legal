# Renovation Agent — AI Media + Funnel Operator

A self-running content + funnel system for the **AI Renovation Advisor** niche.
Faceless brand that teaches homeowners, landlords, property managers, and
small contractors about renovation costs, contractor red flags, permits,
scopes of work, and bid reviews — focused on NYC / NJ pricing.

It is **not** a chatbot. It is a content + funnel operator that:

1. Researches trending topics in the niche (daily)
2. Picks the best ideas and routes each to a platform + format
3. Writes the posts, threads, scripts, captions, and CTAs
4. Drafts the visuals / video prompts
5. Queues everything for human approval
6. Pushes approved content to a scheduler
7. Pulls analytics back, learns what works, repeats winners
8. Captures emails on a lead magnet, sells digital products + bid reviews,
   and routes hot leads to Illyrian Group Corp.

## What's in this repo

```
renovation-agent/
├── README.md                  this file
├── IMPLEMENTATION_PLAN.md     step-by-step build plan with revenue gates
├── config/
│   ├── niche.yaml             niche definition, audience, competitors, keywords
│   ├── brand_voice.md         voice, do/don't, example posts
│   └── monetization.md        offers, pricing ladder, upsell paths
├── schema/
│   └── schema.sql             Postgres / Supabase schema (10 tables)
├── prompts/
│   ├── research_agent.md      finds 20 ideas/day from trends + forums
│   ├── strategy_agent.md      picks winners, assigns platform + format
│   ├── writing_agent.md       drafts posts, threads, scripts, captions
│   ├── visual_agent.md        Sora / Runway / Canva / thumbnail prompts
│   ├── analytics_agent.md     reads platform metrics, recommends pivots
│   ├── funnel_agent.md        landing page copy, email sequences
│   └── sales_agent.md         qualifies inbound leads, drafts replies
├── src/
│   ├── llm.py                 Claude primary + OpenAI fallback wrapper
│   ├── agents.py              one function per agent, all using prompts/
│   ├── pipeline.py            daily orchestrator: research → strategy → writing
│   ├── storage.py             SQLite + JSON store (swap to Postgres in prod)
│   └── cli.py                 `python -m src.cli daily` entry point
├── automation/
│   └── n8n_workflow.json      cron → pipeline → review queue → scheduler
├── funnel/
│   ├── landing_page.html      mirror of /renovation/index.html (single source)
│   ├── lead_magnet_outline.md NYC/NJ Renovation Cost Reality Checklist
│   ├── digital_products.md    7 low-ticket products, $19–$49
│   ├── bid_review_intake.md   $149–$299 paid bid review (mid-ticket)
│   └── email_sequence.md      5-email welcome + offer sequence
├── data/                      generated content lands here as JSON
├── content_calendar.csv       planning template (also produced by pipeline)
├── requirements.txt
├── .env.example
└── .gitignore
```

The lead-magnet landing page itself is also published at
[`/renovation/index.html`](../renovation/index.html) so it ships with the
existing IllyrianHub legal site.

## Quickstart

```bash
cd renovation-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # fill in ANTHROPIC_API_KEY (and optionally OPENAI_API_KEY)
python -m src.cli daily    # runs research → strategy → writing → visual
```

Generated content lands in `data/<YYYY-MM-DD>/` as JSON, ready to review.
Approved drafts get pushed to your scheduler (Buffer / Publer / Typefully)
via the n8n workflow in `automation/`.

## Approval gates

The agent runs autonomously up to the **review queue**. A human (you) must
approve before any of the following are sent:

| Action                                              | Gate    |
| --------------------------------------------------- | ------- |
| Research, idea generation                           | auto    |
| Drafting posts / threads / scripts / captions       | auto    |
| Visual prompt generation                            | auto    |
| Analytics ingestion + recommendations               | auto    |
| Drafting reply text for comments                    | auto    |
| Posting under the brand name                        | approve |
| Quoting **specific dollar pricing** for a project   | approve |
| Legal / code / permit claims                        | approve |
| Paid ad spend                                       | approve |
| Refunds, contracts, client commitments              | approve |

These gates are enforced in `src/pipeline.py` (`REQUIRES_APPROVAL` set) and
re-stated in every writing prompt.

## What's NOT done yet (and why)

- **Posting integration.** The pipeline writes drafts; it does not yet POST
  to X / TikTok / IG. Plug in Buffer / Publer / Typefully API keys in
  `automation/n8n_workflow.json`. Not done because we don't have your
  credentials and posting is the highest-risk action.
- **Analytics pull.** `prompts/analytics_agent.md` is ready but the loader
  in `src/agents.py` reads from a CSV stub. Wire up X API v2 + TikTok
  Creator Center exports next.
- **Stripe / Gumroad checkout.** Lead magnet form posts to `/api/subscribe`
  which you'll point at ConvertKit / Beehiiv. Product checkout links in
  `digital_products.md` are placeholders.
- **CRM.** Lead intake is in `bid_review_intake.md` (form schema). Wire up
  to Airtable or HubSpot.

See `IMPLEMENTATION_PLAN.md` for the full punch list with revenue gates.

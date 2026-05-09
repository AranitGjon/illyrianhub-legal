# Implementation Plan

Goal: an AI-operated media + funnel business in the **AI Renovation Advisor**
niche that generates **$500 first revenue → $2,000/mo → consistent NYC/NJ
construction leads** for Illyrian Group Corp.

The plan is organised in revenue gates. Don't build the next phase until the
current one has produced results.

---

## Phase 0 — Foundation (this commit)

Already done in this branch:

- [x] Niche definition + brand voice (`config/`)
- [x] Database schema (`schema/schema.sql`)
- [x] Prompt templates for all 7 agents (`prompts/`)
- [x] Python pipeline that runs research → strategy → writing → visual
      and writes JSON to `data/` (`src/`)
- [x] n8n workflow skeleton (`automation/n8n_workflow.json`)
- [x] Landing page at `/renovation/` with email capture
- [x] Lead magnet outline (NYC/NJ Renovation Cost Reality Checklist)
- [x] 5-email welcome sequence
- [x] 7 low-ticket digital product outlines
- [x] Mid-ticket bid-review intake spec
- [x] Approval gates documented in code

**Acceptance:** `python -m src.cli daily` produces a `data/<date>/` folder
containing 20 ideas, 5 X posts, 1 short video script, and (weekly) 1 thread.

---

## Phase 1 — Manual loop, prove the content works (Week 1–2)

Goal: post for 14 consecutive days and get **>5,000 impressions on a single
post** before automating anything.

1. Set up faceless brand
   - [ ] Pick a handle. Recommended: `@RenoRealityAI` or `@RenoRedFlags`.
   - [ ] X account, TikTok, IG, YouTube. Same handle on all four.
   - [ ] Bio: "AI breaks down NYC/NJ renovation costs, scopes, and contractor
         red flags. Free checklist below."
   - [ ] Profile pic: simple geometric mark (no face).
2. Get API keys
   - [ ] `ANTHROPIC_API_KEY` from console.anthropic.com
   - [ ] `OPENAI_API_KEY` (fallback) from platform.openai.com
   - [ ] Drop both in `renovation-agent/.env`
3. Run the pipeline daily
   - [ ] `python -m src.cli daily` every morning, 7am
   - [ ] Review the 5 X drafts, pick 3, light-edit, post manually
   - [ ] Post 1 short script as TikTok / Reel / Short
4. Track manually in `content_calendar.csv`
   - [ ] Date, platform, post URL, hook, format, views, likes, comments,
         shares, follows
5. Decision gate
   - **Pass:** if any post crosses 5k impressions, advance to Phase 2.
   - **Fail:** if 14 days with no traction, change the *hook style* (not
     the niche). Update `prompts/writing_agent.md` "hook patterns" section.

---

## Phase 2 — Lead magnet live, start collecting emails (Week 2–3)

Goal: **100 email subscribers** from the lead magnet.

1. Publish landing page
   - [ ] Push branch, deploy to whatever hosts the existing `/privacy` and
         `/terms` pages.
   - [ ] Map `renovation.illyrianhub.com` (or `illyrianhub.com/renovation`)
         to `/renovation/index.html`.
2. Connect form to email provider
   - [ ] Beehiiv (recommended — newsletter + pixel) or ConvertKit.
   - [ ] Replace `action="/api/subscribe"` in `renovation/index.html` with
         your provider's endpoint.
3. Build the lead magnet PDF
   - [ ] Use `funnel/lead_magnet_outline.md` as the source.
   - [ ] Lay out in Canva or Google Docs → export PDF.
   - [ ] Host on Google Drive (anyone-with-link) and put the link in
         provider's "welcome" email.
4. Wire the welcome sequence
   - [ ] Paste the 5 emails from `funnel/email_sequence.md` into the
         provider, set send delays (0, 1d, 3d, 5d, 7d).
5. Drive traffic
   - [ ] Every X / TikTok bio link → landing page.
   - [ ] CTA at the end of every thread.
   - [ ] One pinned post on each profile.
6. Decision gate
   - **Pass:** 100+ subs and >25% open rate. Advance to Phase 3.
   - **Fail:** if click-through from posts is <2%, the hook on the post is
     wrong. If click-through is fine but signup rate is <30%, the landing
     page promise is wrong.

---

## Phase 3 — First revenue, low-ticket products (Week 3–6)

Goal: **first $500** from digital products. 17 sales × $29 average = $493.

1. Pick the first product
   - [ ] Recommended: "Bathroom Renovation Scope of Work Template" — $29.
   - [ ] Reason: bathrooms are the #1 search topic and the scope is short
         enough to deliver fast.
2. Build it
   - [ ] Use `funnel/digital_products.md` Product 1 outline.
   - [ ] Write in Google Docs → export PDF + editable .docx + Notion link.
   - [ ] Bundle = PDF + DOCX + Notion duplicate link.
3. Sell it
   - [ ] Stripe Payment Link or Gumroad. Gumroad is faster.
   - [ ] Email 4 of the welcome sequence already pitches this — just drop
         the link in.
   - [ ] Pin a sales post on each profile.
4. Build product 2 only after product 1 has 5 sales.
5. Decision gate
   - **Pass:** $500 collected. Advance to Phase 4.
   - **Fail:** if landing page converts but product doesn't, the offer is
     wrong (price, deliverable, or trust). If the email list doesn't
     convert, the welcome sequence is too soft — tighten Email 4.

---

## Phase 4 — Mid-ticket: paid bid reviews (Week 6–10)

Goal: **$2,000 / month** recurring. 10 bid reviews × $199 = $1,990.

1. Publish the bid-review intake
   - [ ] Use `funnel/bid_review_intake.md` as the form schema.
   - [ ] Build form in Tally, Typeform, or Airtable Forms.
   - [ ] Stripe link as the gate — pay before submitting estimate.
2. Wire the agent
   - [ ] `prompts/sales_agent.md` already drafts the review skeleton.
   - [ ] **Approval gate**: you read every review before it goes out.
         Never let the agent send a review unread.
3. Pricing
   - [ ] $149 single-bid review, $299 two-bid comparison.
4. Promotion
   - [ ] Add to Email 5 of the welcome sequence.
   - [ ] Mention in 1 of every 7 X posts ("Got a renovation estimate? I
         review them — link in bio").
5. Decision gate
   - **Pass:** consistent $2k/mo for 2 months. Advance to Phase 5.

---

## Phase 5 — Lead routing to Illyrian Group Corp. (ongoing)

Goal: at least **2 qualified NYC/NJ project leads / month** routed to your
real construction business.

1. Lead qualification rules (already in `prompts/sales_agent.md`)
   - Location must be NYC, Long Island, or NJ within 30 mi of the city.
   - Project type: bath, kitchen, full gut, or property turnover.
   - Budget realistic for the scope.
   - Timeline within 6 months.
2. Hand-off
   - Hot lead → Slack / email to you within 1h.
   - You make first contact in your real name and Illyrian Group brand.
   - The faceless content brand never claims to be the contractor.
3. Decision gate
   - **Pass:** 2+ closed projects from agent leads. Now consider paid ads.

---

## Phase 6 — Scale (only after Phase 5 works)

- Paid ads (Meta + YouTube) on the proven hooks.
- Second niche channel (commercial renovation? landlord turnovers?).
- Sponsorships (material brands, permit-expediter services).
- Hire one part-time editor to cut shorts from your phone footage.

Do not start Phase 6 until Phase 5 has produced at least 2 closed projects.
The temptation will be to scale on engagement metrics; resist.

---

## Standing rules

- **Approval gates are non-negotiable.** Re-read the table in `README.md`
  every time you change a prompt.
- **No specific pricing without your approval.** The writing agent must say
  "ranges in NYC are typically X–Y" not "your bath will cost $Z".
- **No legal / permit claims without your approval.** "Check your local
  DOB" is fine; "you need a Type-2 permit" is not.
- **The faceless brand and Illyrian Group Corp. are separate.** The brand
  educates; Illyrian Group sells construction. Never blur them in copy.

---

## Cost ceiling

Until Phase 3 has produced revenue, monthly spend cap is **$50**:

- Anthropic API: ~$15/mo at MVP volume
- OpenAI API (fallback): ~$5/mo
- Beehiiv free tier: $0
- Gumroad: 10% of sales, no fixed cost
- Domain / hosting: already paid

If spend exceeds $50/mo before $500 revenue, stop and debug.

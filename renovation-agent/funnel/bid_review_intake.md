# Bid Review Intake — Mid-Ticket Offer

The paid bid review is the highest-ROI offer in the funnel. The customer
pays first, then submits the estimate. The sales agent drafts a
structured review, runs a self-check, and ships the PDF directly to
the customer if its own confidence ≥ 0.85. Below threshold, the
runtime auto-refunds and sends an apology drafted by the funnel agent.
No human in the loop.

## Pricing

| Tier                   | Price | Deliverable                          | Turnaround |
| ---------------------- | ----- | ------------------------------------ | ---------- |
| Single bid review      | $149  | 2-page PDF marked up against the     | 48h        |
|                        |       | NYC/NJ checklist                     |            |
| Two-bid comparison     | $299  | 3-page PDF: side-by-side normalized  | 72h        |
|                        |       | + recommendation                     |            |

**Refund policy:** automatic. If the agent's self-check confidence is
below the auto-ship threshold (the bid is already buttoned up, the
upload is unreadable, or the agent can't generate three actionable
contractor questions), the runtime issues a full refund within
48 hours and the funnel agent sends an apology email. The customer
never has to ask.

## Intake form schema

Build the form in Tally / Typeform / Airtable Forms. Stripe Payment
Link is the gate — they pay before they get the form URL.

### Step 1 — Project basics

| Field            | Type        | Required | Notes                         |
| ---------------- | ----------- | -------- | ----------------------------- |
| email            | email       | yes      | sets account, used for delivery |
| name             | text        | yes      |                               |
| project_type     | radio       | yes      | bath / kitchen / full_gut / turnover / other |
| location         | text        | yes      | borough or city + state       |
| zip              | text (5)    | yes      |                               |
| building_type    | radio       | yes      | co-op / condo / single_family / multi_family / commercial |
| year_built       | number      | no       | flags pre-1978 (lead) / pre-1980 (asbestos) considerations |

### Step 2 — Scope context

| Field                        | Type        | Required |
| ---------------------------- | ----------- | -------- |
| sqft                         | number      | yes      |
| plumbing_relocation          | radio       | yes      | yes / no / unsure |
| structural_changes           | radio       | yes      | yes / no / unsure |
| permit_status_known          | radio       | yes      | yes / no |
| permit_filer                 | text        | no       | who's filing, if applicable |
| customer_picked_materials    | longtext    | no       | what's been picked already |
| customer_questions           | longtext    | no       | "what worries you about this bid?" |

### Step 3 — Estimate upload

| Field            | Type        | Required | Notes                              |
| ---------------- | ----------- | -------- | ---------------------------------- |
| estimate_files   | file (pdf, jpg, png) | yes | up to 10MB. PDF preferred. |
| second_estimate_files | file | only for comparison tier |
| contractor_company_known | radio | yes | named / blind |

If `contractor_company_known = blind`, the customer can redact
contractor names. We don't critique companies, just documents.

### Step 4 — Confirmation

Show:
- Order summary (price, deliverable, turnaround)
- "What you'll get" preview (sample first page of a real review,
  redacted)
- Refund policy
- Submit button

## Stripe Payment Link setup

Two products in Stripe:

```
Product 1
  Name: Bid Review — Single Bid (NYC/NJ)
  Price: $149.00 USD, one-time
  After-payment URL: https://forms.<your-form>.com/intake?tier=single
  Description: 48-hour turnaround. Full refund if no actionable findings.

Product 2
  Name: Bid Review — Two-Bid Comparison (NYC/NJ)
  Price: $299.00 USD, one-time
  After-payment URL: https://forms.<your-form>.com/intake?tier=compare
  Description: 72-hour turnaround. Full refund if no actionable findings.
```

After-payment URL passes a `?tier=` param — the form uses it to lock the
tier so the customer can't switch tiers post-payment.

## Internal workflow (fully automated)

1. Stripe webhook → create record in `bid_reviews` table (status `intake`).
2. Customer fills form → record updated with files + scope info.
3. Pipeline picks up new intake records (n8n cron every 30 min) → calls
   `agents.run_sales(mode="bid_review_draft", payload=...)`.
4. **Auto-ship gate.** The sales agent emits `ship_decision`:
   - `ship` (confidence ≥ 0.85) → runtime renders the PDF and emails it
     to the customer. Status flips to `sent`.
   - `rewrite_once` → runtime calls the agent again with the prior
     draft. If still under threshold, treat as `do_not_ship_auto_refund`.
   - `do_not_ship_auto_refund` → runtime triggers a Stripe refund and
     sends the funnel-agent-drafted apology email. Status `refunded`.
5. 7 days after `sent`, runtime sends a follow-up email: "did the
   review help? have you sent the three contractor questions yet?"

## Output format (the PDF customer receives)

Single-bid review (2 pages):

**Page 1 — Summary**
- Project: <type>, <location>, <sqft> sqft
- Scope coverage score: X/10
- Top 3 things missing
- Top 3 allowance / change-order risks
- Permit posture flag (if applicable)
- One-paragraph plain-English summary

**Page 2 — Three questions for your contractor**
- Three specific, copy-paste-ready questions tailored to the bid
- A footer with the disclaimer:

> RenoReceipts is an editorial brand. This review is informational,
> not a code or legal opinion. Confirm permit and code specifics with
> your filing professional or local DOB / construction office.

Two-bid comparison (3 pages): page 1 summary, page 2 normalized
side-by-side line item table, page 3 recommendation + three questions
for each contractor.

## Auto-ship safety net

The brand moat is being right. The agent's self-check is the gate, but
the system has three additional safety nets that all run automatically:

1. **Hard rules in the sales prompt** — no specific reader pricing, no
   code/permit declarations, no named-contractor dunking, three
   actionable questions required. Any failure forces
   `ship_decision: "do_not_ship_auto_refund"`.
2. **Confidence floor** — `POST_CONFIDENCE_THRESHOLD` env (default
   0.85) is the auto-ship threshold. Lower it carefully; raise it any
   time you see a bad review go out.
3. **Auto-refund preference** — when in doubt, the agent is instructed
   to refund. A clean refund is a feature, not a failure. We'd rather
   ship 80% of paid reviews and keep the brand intact than ship 100%
   and get one wrong.

If a bad review ever does ship, log it in `data/bad_reviews.md`,
tighten the relevant prompt section, and raise
`POST_CONFIDENCE_THRESHOLD` for the bid_review_draft mode in
`src/posting.py` until you've recalibrated.

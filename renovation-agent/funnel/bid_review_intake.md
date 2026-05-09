# Bid Review Intake — Mid-Ticket Offer

The paid bid review is the highest-ROI offer in the funnel. The customer
pays first, then submits the estimate. The agent drafts a structured
review. **You read every review before it ships.**

## Pricing

| Tier                   | Price | Deliverable                          | Turnaround |
| ---------------------- | ----- | ------------------------------------ | ---------- |
| Single bid review      | $149  | 2-page PDF marked up against the     | 48h        |
|                        |       | NYC/NJ checklist                     |            |
| Two-bid comparison     | $299  | 3-page PDF: side-by-side normalized  | 72h        |
|                        |       | + recommendation                     |            |

**Refund policy:** if the review identifies nothing actionable, full
refund. (Has happened twice in the last year — both bids were already
buttoned up. Rare.)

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

## Internal workflow

1. Stripe webhook → create record in `bid_reviews` table (status `intake`).
2. Customer fills form → record updated with files + scope info.
3. Pipeline picks up new intake records (n8n cron every 30 min) → calls
   `agents.run_sales(mode="bid_review_draft", payload=...)` → stores
   draft in `draft_review` field, status flips to `drafted`.
4. **Approval gate.** Aranit (or designate) reads the draft, makes
   edits, sets status to `approved`.
5. Pipeline emails the customer the final PDF (status `sent`).
6. 7 days later, follow-up email asks: "did it help? would you book a
   GC quote?"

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

> Reno Reality AI is an editorial brand. This review is informational,
> not a code or legal opinion. Confirm permit and code specifics with
> your filing professional or local DOB / construction office.

Two-bid comparison (3 pages): page 1 summary, page 2 normalized
side-by-side line item table, page 3 recommendation + three questions
for each contractor.

## Approval template (internal)

When the agent's draft is ready, this email goes to Aranit:

```
Subject: Bid review ready for approval — <customer email> (<project>)

Customer: <name>, <email>
Project: <type>, <location>
Coverage score: <X>/10
Flags: <count>
Files: <links>

Draft review: <link to admin URL>

Approve / Edit / Refund?
```

Don't auto-send anything that comes from the bid review agent. The brand
moat is being right; one bad review burns it.

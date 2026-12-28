# Homepage Copy & Wireframe — `/`

**Page title (SEO):** `PayoutOS — Find Out Where Your Marketplace Money Went`  
**Meta description:** `Reconcile Amazon India settlements against bank deposits, investigate unexplained deductions, and keep an evidence-backed record of unresolved cash differences. Open-source core, human-in-the-loop operations.`  
**Primary audience:** Indian e-commerce sellers (₹20L–₹2Cr/month online sales), finance controllers, and accounting/bookkeeping firms.

---

## Section 1 — Navigation bar

- **Logo:** PayoutOS
- **Links:** Amazon India · Settlement Health Check · Open Source · For Accounting Firms
- **Right CTA:** `Inspect Sample Report` (secondary) · `Check Your Settlements` (primary)

---

## Section 2 — Hero

**Eyebrow:** `E-COMMERCE FINANCIAL CONTROL · AMAZON INDIA FIRST`

**H1:**  
# Find out where your marketplace money went.

**Subheadline:**  
PayoutOS reconciles marketplace settlements against bank deposits, turns unexplained differences into evidence-backed investigation cases, and helps your finance team decide what actually needs action.

**Primary CTA:** `Partner Workflow for Accounting Firms` → `/for/accounting-firms`  
**Secondary CTA:** `Run the Settlement Health Check` → `/tools/settlement-health-check`

**Trust strip (below buttons — concise, honest):**  
- Apache-2.0 open-source core
- Local-first CSV analysis (no external LLM calls by default)
- Deterministic decimal arithmetic
- Built for human & accountant review

---

## Section 3 — The real problem (recognition, not jargon)

**H2:** Sales are growing. Your bank balance tells a different story.

**Copy:**  
No e-commerce owner wakes up wanting a better transaction-matching script. You want answers to simple financial questions:

- Why is the deposit in our bank lower than last month's sales?
- Which differences are just settlement timing or reserves—and which deserve a closer look?
- Can we afford to reorder inventory right now?
- Why is our accountant still asking for another spreadsheet?

Most reconciliation tools stop at dumping a list of **unmatched rows**. PayoutOS starts there.

**3-column contrast strip:**

| What usually happens | What PayoutOS delivers |
| :--- | :--- |
| "Here are 412 unmatched rows." | **Grouped investigation cases** with the rupee amount at issue and age |
| "Settlement differs from sales." | **Expected vs. actual bridge** separating timing, fees, refunds, and reserves |
| "Check it yourself next month." | **Source-row evidence bundle** ready for your accountant or dispute decision |

---

## Section 4 — Core unit: investigation case (not a row)

**H2:** Investigate money, not rows.

**Visual wireframe:** A clean card mockup labelled **`ILLUSTRATIVE SYNTHETIC EXAMPLE`**

```text
CASE #INV-014 · Status: Human Review Required
Category: Possible Fee Discrepancy
Amount at issue: ₹4,850.00 (unverified variance — NOT marked recoverable)
Related orders: 3 delivered orders (Order IDs linked to original CSV rows)
Age: 18 days

Observed facts (from source CSVs):
  - Expected referral fee per rule v1.0: ₹3,120.00
  - Actual fee deducted in settlement:   ₹7,970.00
  - Difference:                          ₹4,850.00

Evidence attached:
  - amazon_settlement_demo.csv (rows 142, 143, 144)
  - amazon_orders_demo.csv (rows 88, 91, 104)

Next action:
  Finance reviewer to verify applicable fee schedule before raising a claim.
  [Approve Classification]  [Request More Evidence]  [Mark Legitimate]
```

**Caption:**  
*Every number above is illustrative synthetic data. PayoutOS never equates an unexplained difference with money owed until a human verifies the evidence.*

---

## Section 5 — How it works (6-step lifecycle)

**H2:** From scattered CSVs to clear financial decisions.

Horizontal flow:

`Data` → `Difference` → `Explanation` → `Evidence` → `Decision` → `Resolution`

1. **Import source files** — Amazon India settlement report, orders report, and bank statement CSV. File fingerprints prevent duplicate events.
2. **Normalise to canonical events** — Decimal arithmetic only. Original dates, descriptions, and row references are preserved.
3. **Reconcile deterministically** — Staged matching handles exact references, date windows, split payouts, and combined bank deposits without forcing ambiguous matches.
4. **Separate legitimate adjustments from exceptions** — Timing differences, reserves, and cross-period refunds are tracked separately from unexplained deductions.
5. **Investigate with evidence** — Related orders, settlements, and bank records are assembled into structured cases with explicit hypotheses.
6. **Review and report** — A human approves, rejects, or escalates each classification. The owner gets one clear report: expected cash, received cash, explained variance, and open exposure.

---

## Section 6 — Built for trust: three layers of financial truth

**H2:** Transparent rules. No black-box accounting.

- **Layer A — Observed facts:** Values parsed directly from your settlement, orders, and bank reports. Never altered or invented.
- **Layer B — Expected treatment:** Versioned rules for fee schedules, refund timing, and reserves.
- **Layer C — Investigation hypotheses:** Possible explanations marked clearly as unverified until supported by evidence and human sign-off.

---

## Section 7 — Open source + managed operations

**H2:** Inspect the engine yourself. Or let us run the workflow for you.

**Two-column cards:**

### Card 1 — Open Source Core (Apache-2.0)
*For developers, technical accountants, and sellers who want full local control.*
- Canonical financial event schema
- Deterministic reconciliation engine & invariants
- Synthetic Amazon India dataset generator
- Local CLI and exception framework
- **CTA:** `Explore on GitHub` → `/open-source`

### Card 2 — Managed Investigation Service
*For growing sellers who want the operational outcome—not another tool to babysit.*
- **Historical Diagnostic** (fixed-scope review of 1–2 past settlement cycles; pricing on diagnostic page)
- **Monthly Managed Reconciliation** (ongoing reconciliation, human exception review, weekly owner summary)
- **Note:** Pricing is scoped to transaction volume and exception complexity.
- **CTA:** `Start with a Health Check` → `/tools/settlement-health-check`

---

## Section 8 — Accounting & bookkeeping firms (partner channel)

**H2:** Already managing e-commerce clients?

**Copy:**  
You already have the client trust and accounting judgment. PayoutOS handles the repetitive settlement parsing, matching, and evidence assembly—so your team can serve more marketplace sellers without proportionally adding headcount.

Your accountants retain complete control of accounting entries and tax decisions.

**CTA:** `See Partner Workflow` → `/for/accounting-firms`

---

## Section 9 — Clear boundaries (what PayoutOS does NOT do)

**H2:** Knowing where software stops matters in finance.

- Does **not** replace Tally, Zoho Books, or your accounting software.
- Does **not** file taxes or provide GST advisory.
- Does **not** modify financial amounts or post automatic ledger entries.
- Does **not** submit marketplace disputes without explicit human approval.
- Does **not** promise that every unexplained variance is recoverable cash.

---

## Section 10 — Final CTA

**H2:** No unexplained financial difference should disappear into a spreadsheet.

**Subheadline:**  
Start safely with our synthetic dataset or run a local-first health check on your own Amazon India exports.

**Buttons:**  
- `Run the Settlement Health Check` → `/tools/settlement-health-check`
- `View Amazon India Workflow` → `/platforms/amazon-india`

---

## Section 11 — Footer

- **Product:** Amazon India · Settlement Health Check · Open Source
- **Partners:** Accounting & Bookkeeping Firms
- **Trust:** Local-First Privacy · Apache-2.0 License · Scope & Limitations
- **Contact:** GitHub Issues · Diagnostic Enquiries

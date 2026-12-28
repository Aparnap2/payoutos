# Lead Magnet Spec: Marketplace Settlement Health Check

**Route:** `/tools/settlement-health-check`  
**Format:** Free, local-first diagnostic (CLI or consented secure upload workflow post-MVP)  
**Primary audience:** Amazon India sellers and bookkeepers who suspect their payout reports don't match bank deposits  
**Role in funnel:**  
`Problem article / LinkedIn / GitHub → Settlement Health Check → Domain expert review → Historical Diagnostic (₹5k–₹15k) → Monthly Managed Service`

---

## 1. Core positioning

### Headline
> **Check your Amazon India settlement health before spending another weekend in spreadsheets.**

### Promise
Upload or run locally against one settlement cycle (plus orders and bank CSV). In minutes, receive a structured **Data Quality & Variance Snapshot** showing what matches, what looks like normal timing/reserves, and what needs investigation—without claiming unverified money is "recoverable".

### What it is NOT
- Not a tax or GST audit.
- Not an automated dispute generator.
- Not a promise of recovered payouts.
- Not a black-box AI guess.

---

## 2. User journey (3 low-friction modes)

Offer three modes to match visitor trust level:

| Mode | Trust required | Experience |
| :--- | :--- | :--- |
| **1. Synthetic preview** | Zero (no files needed) | Instantly inspect a pre-generated Health Check report built from the synthetic Amazon India dataset |
| **2. Local OSS CLI** | Low (files never leave machine) | Download/clone PayoutOS and run the Health Check locally against your own CSVs |
| **3. Guided diagnostic request** | Higher (redacted files shared with consent) | Book a scoped review where our operator + domain reviewer validate one historical cycle |

---

## 3. Required inputs

1. **Amazon India Settlement Report (CSV)** — required
2. **Bank Statement Export (CSV)** — required
3. **Amazon India Orders Report (CSV)** — optional for quick check, recommended for cross-period refund & timing diagnostics

**Validation checks performed before scoring:**
- Required columns detected (schema version logged).
- Missing or malformed dates/amounts flagged with row numbers.
- Exact duplicate file fingerprints or duplicate transaction IDs detected.
- Date-range overlap check between settlement period and bank statement.

---

## 4. Health Check outputs (7 required diagnostic blocks)

1. **Missing Data Warnings** — Missing columns, unparseable rows, date-range gaps between settlement and bank exports.
2. **Settlement Totals** — Gross credits, refunds, fees, fulfilment charges, reserves, adjustments, and expected net payout (decimal arithmetic).
3. **Unmatched Bank Deposits** — Bank credits that could not be matched 1-to-1 or via split/combined payout rules.
4. **Potential Timing Differences** — Settlements or orders falling near period boundaries.
5. **Duplicate Transaction Indicators** — Potential repeated rows across imports or within the same export.
6. **Unexplained Variance** — `Expected bank receipts − Matched actual bank receipts`, explicitly separated from timing and reserves.
7. **Data-Quality Score (0–100)** — Deterministic readiness score (see rubric below) so sellers understand whether their records are clean enough to investigate.

---

## 5. Deterministic data-quality score rubric (v0.1)

Transparent, rule-based (no ML black box):

| Dimension | Weight | Full points when |
| :--- | :--- | :--- |
| Schema completeness | 25 | All required columns present across settlement + bank files |
| Row parse integrity | 20 | Zero malformed amounts, dates, or missing references |
| Period overlap | 20 | Bank statement covers full settlement window + configurable payout lag |
| Duplicate hygiene | 15 | Zero duplicate file fingerprints or duplicate transaction IDs |
| Traceability | 20 | All settlement totals tie back to component line items |

**Bands:**
- `85–100`: Ready for detailed variance investigation
- `60–84`: Usable, with minor data gaps noted
- `< 60`: Fix source export gaps before trusting variance totals

---

## 6. Sample output template (`ILLUSTRATIVE SYNTHETIC EXAMPLE`)

```text
===================================================================
PAYOUTOS — MARKETPLACE SETTLEMENT HEALTH CHECK (SYNTHETIC DEMO)
===================================================================
Platform:          Amazon India
Files analysed:    amazon_settlement_demo.csv, amazon_orders_demo.csv,
                   bank_statement_demo.csv
Period:            01 Dec 2026 – 14 Dec 2026
Data-Quality Score: 88 / 100  (Ready for detailed investigation)

1. DATA WARNINGS
   - [INFO] Bank statement ends 16 Dec 2026 (2 days after cutoff).
   - [WARN] 2 order rows missing delivery date; excluded from timing check.
   - [OK]   0 duplicate file fingerprints.
   - [WARN] 1 potential duplicate transaction ID detected (row 211 vs 214).

2. SETTLEMENT SUMMARY (decimal arithmetic)
   Gross settlement credits:        ₹10,00,000.00
   Refunds & reversals:               -₹84,500.00
   Fees, shipping & adjustments:     -₹3,17,500.00
   Net reserve movement:              -₹25,000.00
   Expected net payout:              ₹5,73,000.00

3. BANK RECONCILIATION
   Matched bank deposits:            ₹5,68,150.00
   Unmatched bank deposits:                     0
   Potential timing differences:           ₹0.00
   Unexplained variance:                ₹4,850.00  <-- needs investigation

4. RECOMMENDED NEXT STEPS
   - Review potential duplicate transaction (rows 211, 214).
   - Open investigation case on ₹4,850.00 unexplained variance.
   - Confirm fee schedule rule version before considering any dispute.

Note: Unexplained variance is NOT classified as recoverable money
until verified with source evidence and human review.
===================================================================
```

---

## 7. Landing page copy for `/tools/settlement-health-check`

### Hero
- **H1:** Marketplace Settlement Health Check (Amazon India)
- **Subhead:** Get a plain-language snapshot of settlement totals, unmatched bank deposits, potential duplicates, timing gaps, and unexplained variance.
- **Trust line:** *Inspect the rules openly. Run locally with zero uploads, or preview with synthetic data first.*

### Conversion bridge (shown after viewing report)
> **Found variances you don't have time to trace?**  
> Request a fixed-scope **Historical Reconciliation Diagnostic** (1–2 past settlement cycles). We reconcile the exports, assemble row-level evidence for every exception, and deliver a reviewed owner summary—without locking you into a monthly contract.

**Buttons:**
- `Request a Historical Diagnostic`
- `Are you an accounting firm? Partner with us →`

---

## 8. Privacy & security commitments

- **Local-first default:** CSVs processed locally in CLI mode; nothing transmitted.
- **Hosted/guided mode (explicit consent only):** Redacted exports accepted; configurable deletion after diagnostic completion; zero data sent to external LLMs without written opt-in.
- **No secrets / no Seller Central credentials:** Never ask for marketplace passwords or banking logins.

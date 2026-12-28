# Amazon India Landing Page — `/platforms/amazon-india`

**Target SEO route:** `/platforms/amazon-india` (primary problem landing page for `/amazon-settlement-reconciliation` intent)  
**Page title (SEO):** `Amazon India Settlement Reconciliation & Payout Investigation | PayoutOS`  
**Meta description:** `Why doesn't your Amazon India payout match your sales or bank deposit? Reconcile settlements, refunds, reserves, and fees with full source-row traceability.`  
**Primary keyword cluster:** Amazon seller settlement not matching bank deposit · Amazon India payout reconciliation · Amazon settlement report explained · Amazon fee discrepancy investigation

---

## Section 1 — Hero

**Eyebrow:** `AMAZON INDIA · SETTLEMENT-TO-BANK RECONCILIATION`

**H1:**  
# Reconcile Amazon India settlements against your bank deposits—and explain every gap.

**Subheadline:**  
Your Amazon sales report, settlement report, and bank statement never tell the same story for the same week. PayoutOS bridges the gap, separates normal timing and reserve movements from unexplained deductions, and builds evidence-backed cases for human review.

**Primary CTA:** `Try the Settlement Health Check` → `/tools/settlement-health-check`  
**Secondary CTA:** `Download Synthetic Sample Files` → `/open-source`

---

## Section 2 — Why Amazon India sales never equal bank deposits

**H2:** Five reasons your bank deposit looks lower than your sales.

| Mechanism | What happens | Common mistake | How PayoutOS handles it |
| :--- | :--- | :--- | :--- |
| **Settlement timing** | Orders ship in one cycle; payout lands days later | Flagging unsettled orders as missing cash | Tracks order-to-settlement cutoff windows explicitly |
| **Fees & fulfilment** | Referral, closing, shipping, FBA, and ad deductions reduce payouts | Comparing gross sales directly to bank credit | Reconciles net settlement from component credit/debit events |
| **Cross-period refunds** | A return in Month 2 belongs to an order sold in Month 1 | Losing link to the original sale or misreading margin | Links refund events back to original order IDs across periods |
| **Reserves** | Funds are withheld temporarily and released in a later cycle | Treating reserves as permanent deductions | Tracks withheld amounts separately and matches future releases |
| **Split / combined deposits** | Bank transfers group or split settlement batches | Failing on 1-to-1 spreadsheet lookups | Supports many-to-one and one-to-many payout matching |

---

## Section 3 — Inputs & outputs (practical, concrete)

**H2:** What you bring in. What you get out.

### Supported CSV inputs
1. **Amazon India Settlement Report** (required)
2. **Amazon India Orders Report** (required)
3. **Bank Statement CSV** (required)
4. **Returns / Refunds Report** (optional, improves cross-period tracing)

### Outputs you receive
- **Expected vs. Actual Cash Bridge** — Gross credits, fees, refunds, reserves, expected settlement, actual bank receipts, and unexplained variance.
- **Exception Register** — Categorised by timing, reserve, refund, fee discrepancy, missing event, duplicate event, bank mismatch, or unclassified.
- **Evidence-Linked Investigation Cases** — Every finding points directly to the exact source file and row ID.
- **Aging Tracker** — Highlights which unresolved items are getting older so nothing slips past dispute windows.
- **Owner Summary** — Plain-language breakdown separating *confirmed differences* from *items needing review*.

---

## Section 4 — Illustrative settlement bridge

**Badge:** `ILLUSTRATIVE SYNTHETIC EXAMPLE — NOT REAL SELLER DATA`

```text
Period: 01 Dec 2026 – 14 Dec 2026 (Amazon India Demo Dataset)

Gross settlement credits (orders settled in period)   ₹10,00,000.00
  (-) Refunds & reversals                              -₹84,500.00
  (-) Marketplace commissions & closing fees          -₹1,42,000.00
  (-) Fulfilment, shipping & storage charges          -₹1,18,000.00
  (-) Advertising deductions                           -₹45,000.00
  (-) Reserve withheld this cycle                      -₹60,000.00
  (+) Prior reserve released                            ₹35,000.00
  (-) Tax deductions / adjustments                     -₹12,500.00
-------------------------------------------------------------------
Expected settlement payout                              ₹5,73,000.00
Matched bank deposits received                          ₹5,68,150.00
-------------------------------------------------------------------
Unexplained variance (open investigation)                  ₹4,850.00
```

**Important note displayed directly under the table:**  
`₹4,850.00 is an unexplained variance requiring evidence review—it is NOT claimed as recoverable money.`

---

## Section 5 — How reconciliation runs safely

**H2:** Conservative matching. Zero silent guesses.

PayoutOS runs a staged deterministic matching pipeline:

1. Exact external reference
2. Exact transaction identifier
3. Exact amount and date
4. Amount within a configurable date window
5. Split / combined payout matching
6. Rule-based relationship inference
7. Human review

If a match is ambiguous, PayoutOS **refuses to force it**. Ambiguous items move to human review with all candidate records attached.

---

## Section 6 — Built for both sellers and their accountants

**H2:** Keep your accountant in control.

- **For sellers & founders:** Get one clear view of expected vs. received cash without digging through settlement CSVs.
- **For bookkeepers & CA firms:** Receive pre-assembled evidence rows and structured classifications instead of starting every month from raw exports.
- **What stays human:** Accounting judgments, GST treatment, dispute submission, and write-off approvals.

---

## Section 7 — FAQ (SEO + objection handling)

**Q: Do I have to connect live Seller Central APIs or share passwords?**  
No. The MVP works strictly with CSV exports you download yourself. You can inspect and run the open-source engine locally without uploading data.

**Q: Will PayoutOS send my financial data to an LLM?**  
Not by default. Matching and arithmetic are deterministic and use decimal math. External AI processing requires explicit consent.

**Q: Does PayoutOS guarantee it will recover money from Amazon?**  
No. We identify unexplained differences, separate legitimate adjustments from anomalies, and assemble supporting evidence. Your team or accountant decides whether to raise a claim.

**Q: Can I test this before sharing real records?**  
Yes. Use our synthetic Amazon India dataset and sample report to verify how PayoutOS handles fees, refunds, reserves, and split payouts.

**Q: How much does a managed review cost?**  
We scope fixed-scope **Historical Diagnostics** and **Monthly Managed Reconciliation** based on transaction volume, exception complexity, and review frequency. Indicative test ranges are published on our Historical Diagnostic and Accounting Firm Partner pages.

---

## Section 8 — Bottom CTA

**H2:** Check one settlement cycle before committing to anything.

- `Run the Settlement Health Check` → `/tools/settlement-health-check`
- `Inspect the Open-Source Engine` → `/open-source`
- `Request a Historical Diagnostic` (contact / intake form)

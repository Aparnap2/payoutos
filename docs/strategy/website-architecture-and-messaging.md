# PayoutOS — Public Website Architecture & Messaging Guide

**Version:** 0.1  
**Date:** December 2026  
**Initial Market:** India (Amazon India first)  
**Primary Buyers:** E-commerce owners/finance controllers (direct) and accounting/bookkeeping firms managing marketplace sellers (partner channel)

---

## 1. Strategic positioning

### Primary promise
> **Find out where your marketplace money went.**

### Supporting statement
PayoutOS helps e-commerce sellers and their finance teams reconcile marketplace settlements against bank deposits, investigate unexplained deductions, and keep an evidence-backed record of unresolved cash differences.

### Category framing
- **Say:** Financial investigation and cash-control system for e-commerce sellers; managed marketplace reconciliation; evidence-backed settlement review.
- **Do not lead with:** "AI-powered", "autonomous AI agents", "AI accounting", "recover lost money automatically".
- **Why:** AI is implementation detail. Buyers purchase fewer errors, faster close, clear accountability, and confidence in their bank balance.

---

## 2. How the website resolves the three trust barriers

| Trust Barrier | What the visitor asks | Public website evidence |
| :--- | :--- | :--- |
| **Technical trust** | Does this actually work without breaking my numbers? | Open-source Apache-2.0 core, local-first execution, synthetic Amazon India dataset, deterministic matching rules, decimal arithmetic, 100% source row traceability |
| **Domain trust** | Do you understand refunds, reserves, fees, and accounting boundaries? | Clear discrepancy taxonomy, explicit non-goals (no tax filing / no autonomous ledger writes), separation of facts vs. hypotheses, human/accountant review loop |
| **Commercial trust** | Can I safely share data or delegate this work? | Start with synthetic data or local CLI, redacted historical diagnostic before monthly engagement, explicit data-privacy boundary (no external LLM calls by default), white-label partner path for accounting firms |

---

## 3. Website sitemap & launch phasing

Build **Phase 1** pages first. Do not launch dozens of thin programmatic SEO pages before validating the core investigation workflow with real seller data.

### Phase 1 — Launch foundation (build now)

| Route | Page | Primary audience | Primary CTA | Search intent |
| :--- | :--- | :--- | :--- | :--- |
| `/` | Homepage | Owners, finance leads, accounting firms | Run the Settlement Health Check / View sample report | Brand / category |
| `/platforms/amazon-india` | Amazon India Settlement Reconciliation | Amazon India sellers & bookkeepers | Try Settlement Health Check / Request diagnostic | Problem + tool (Cluster A) |
| `/tools/settlement-health-check` | Marketplace Settlement Health Check (Lead Magnet) | Sellers with confusing payouts | Run local check or inspect synthetic sample | Action / evaluation |
| `/open-source` | Open Source Engine | Developers, technical accountants | Inspect on GitHub / Run locally | Technical trust |
| `/for/accounting-firms` | For Accounting & Bookkeeping Firms | 5–25 person CA/bookkeeping practices | Book a partner walkthrough | Partner / white-label (Cluster E) |

### Phase 2 — After first synthetic + real pilot proof

| Route | Purpose |
| :--- | :--- |
| `/problems/settlement-mismatch` | Explain why sales ≠ bank deposits (timing, fees, refunds, reserves) |
| `/problems/reserve-deductions` | Reserve withholding & cross-period release tracking |
| `/problems/fee-discrepancies` | Expected vs. actual fee verification workflow |
| `/problems/refund-reconciliation` | Cross-period refund tracing without false discrepancies |
| `/guides/reconcile-amazon-payouts` | Step-by-step guide with downloadable synthetic CSVs |
| `/case-studies` | Real, permissioned pilot results (never fabricated) |

### Phase 3 — Expansion (only after Amazon India is reliable)

- `/platforms/shopify`
- `/platforms/flipkart`
- `/product/evidence-management`
- Periodic *Marketplace Cash Visibility Report* (anonymised aggregate data only)

---

## 4. Messaging guardrails (say vs. avoid)

| Avoid | Say instead |
| :--- | :--- |
| "Our AI agent automates your accounting." | "Every variance becomes an evidence-backed investigation case reviewed by a human." |
| "Recover thousands in hidden Amazon fees." | "Identify unexplained deductions and assemble the source evidence before deciding whether to dispute." |
| "Unmatched row = missing money." | "Most unmatched items are timing differences, reserves, or cross-period refunds. We separate legitimate adjustments from items worth investigating." |
| "100% automated, zero finance work." | "Deterministic rules handle matching; humans approve classifications, exceptions, and financial decisions." |
| "Trusted by 500+ sellers" (before true) | "Inspect the open-source engine and test it on our synthetic Amazon India dataset today." |
| "Replaces Tally / Zoho Books." | "Works alongside your existing accounting software and accountant." |

---

## 5. Core visual / conceptual framework for all pages

Every landing page should visually reinforce the shift from **raw rows** to **resolved cases**:

```text
Data -> Difference -> Explanation -> Evidence -> Decision -> Resolution
```

And the three-layer financial truth model:

1. **Observed facts** (from settlement, orders, and bank CSVs)
2. **Expected treatment** (versioned fee, refund, and reserve rules)
3. **Hypotheses** (proposed causes awaiting human approval)

---

## 6. Conversion funnel & CTAs matched to awareness

| Stage | Visitor mindset | Appropriate CTA |
| :--- | :--- | :--- |
| **Unconvinced / exploring** | "Show me how this thinks without touching my data." | View sample investigation report / Inspect synthetic dataset on GitHub |
| **Problem-aware seller** | "My Amazon payout looks off this month." | Run the free Settlement Health Check (local-first) |
| **Ready to verify historical data** | "Can you check our last 1–2 settlement cycles?" | Request a fixed-scope Historical Diagnostic (₹5k–₹15k test range) |
| **Accounting / BPO firm** | "My team wastes hours chasing seller settlement sheets." | Explore white-label partner workflow |

---

## 7. Technical SEO checklist (for Phase 1 build)

- Static, fast HTML (no client-only rendering for core landing copy).
- Unique `<title>` and `<meta name="description">` per page.
- Single clear `<h1>` matching the visitor's real problem (not abstract jargon).
- Clean canonical URLs and XML sitemap.
- Internal links connecting `/` → `/platforms/amazon-india` → `/tools/settlement-health-check` → `/open-source` → `/for/accounting-firms`.
- SoftwareApplication structured data only on pages accurately describing released capabilities.
- Explicit labels on all synthetic/illustrative numbers in screenshots and copy.
- No fabricated metrics, testimonials, or recovery percentages.

---

## 8. Immediate content & proof roadmap

1. **Publish synthetic Amazon India dataset** with planted edge cases (timing difference, reserve hold/release, cross-period refund, fee variance, split bank deposit, duplicate row).
2. **Render one real sample owner report** from that synthetic dataset.
3. **Ship Phase 1 pages** (`/`, `/platforms/amazon-india`, `/tools/settlement-health-check`, `/open-source`, `/for/accounting-firms`).
4. **Replace illustrative walkthroughs** with anonymised findings only after completing a permissioned seller pilot.

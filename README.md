# PayoutOS

**Know what you earned, what you should have received, what actually reached your bank, and what still needs investigation.**

PayoutOS is an open-source financial investigation and reconciliation engine for e-commerce sellers and their finance teams. Its initial focus is **Amazon India** settlement-to-bank reconciliation.

> [!NOTE]
> **Project status:** Early foundation (v0.1 — specification, website/messaging, and architecture stage). Implementation of the canonical event model, synthetic Amazon India dataset generator, and deterministic reconciliation engine is next. Do not rely on this repository for production financial reporting yet.

---

## 1. What business problem does this solve?

E-commerce sellers operate across marketplaces, payment gateways, fulfilment providers, and banks. Those systems rarely agree on the same period:

- Orders are recorded as sales before funds are settled.
- Marketplace commissions, fulfilment/shipping charges, and advertising deductions come out of settlements.
- Refunds issued in one period often belong to orders from an earlier period.
- Reserves are withheld and released weeks later.
- Bank deposits combine multiple settlements—or split one settlement across transfers.

Most reconciliation tools stop at producing a list of **unmatched rows**. The owner or bookkeeper is left to investigate every exception manually.

PayoutOS converts unexplained settlement differences into **evidence-backed investigation cases**, linking every finding back to original source rows and separating confirmed facts from open hypotheses.

---

## 2. What input files does it support?

Initial target inputs (CSV, local-first):

| File | Purpose | Status |
| :--- | :--- | :--- |
| Amazon India Settlement Report | Credits, fees, refunds, reserves, adjustments, payout totals | Planned (P0) |
| Amazon India Orders Report | Order-level lifecycle context and delivery references | Planned (P0) |
| Bank Statement CSV | Actual deposits received in the seller's bank account | Planned (P0) |
| Returns / Refunds Report (optional) | Cross-period refund tracing and verification | Planned (P0) |

Post-MVP planned adapters: Shopify (P1), Flipkart (P1).

---

## 3. What output does it generate?

Every reconciliation run is designed to produce:

1. **Canonical Financial Events** — Normalised records preserving original amounts (decimal arithmetic only), dates, descriptions, file fingerprints, and source row provenance.
2. **Traceable Matches** — Staged deterministic matches (exact reference → transaction ID → exact amount/date → windowed amount → split/combined payout → rule-based relationship inference → human review). Each match records its method, variance, and applied rule.
3. **Exception & Investigation Cases** — Unresolved differences classified as timing differences, reserve movements, refund adjustments, fee discrepancies, missing events, duplicate events, bank mismatches, possible incorrect deductions, or unclassified items.
4. **Owner Summary Report** — Expected settlement vs. actual bank deposits, reconciled amount, unexplained variance, aging of unresolved cases, and actions requiring human approval.
5. **Audit Log** — Complete record of imports, rule versions, classifications, and reviewer decisions.

---

## 4. Can I run it locally?

**Yes — local-first by design.**

PayoutOS is built so sellers, accountants, and developers can inspect the rules and run reconciliations on their own machines without sending financial data to an external LLM or cloud vendor by default.

Target developer workflow (once the Python core ships):

```bash
# Planned quickstart (not yet implemented)
# uv sync
# uv run payoutos generate-synthetic --out ./data/synthetic
# uv run payoutos reconcile \
#   --settlement ./data/synthetic/amazon_settlement.csv \
#   --orders ./data/synthetic/amazon_orders.csv \
#   --bank ./data/synthetic/bank_statement.csv \
#   --out ./out/report
```

**Planned privacy guarantee:** No financial records leave your machine or are sent to external AI models without explicit opt-in consent.

---

## 5. What does it NOT do?

To keep financial integrity and liability boundaries clear, PayoutOS explicitly **does not**:

- Replace your accounting software (Tally, Zoho Books, QuickBooks, etc.).
- Produce tax returns or provide GST/tax advisory.
- Make autonomous accounting entries or write to your ledger automatically.
- Automatically submit marketplace dispute claims without human approval.
- Treat an unexplained variance as guaranteed recoverable money.
- Silently force ambiguous transaction matches.
- Use LLMs to modify financial amounts or invent missing facts.

---

## Architecture overview

PayoutOS separates financial truth into three strict layers:

1. **Observed facts** — Immutable records parsed directly from source CSVs (decimal arithmetic only, 100% row traceability).
2. **Expected financial treatment** — Versioned, platform-specific rules (fee schedules, refund rules, reserve lifecycle, settlement timing).
3. **Investigation hypotheses** — Competing explanations with supporting/contradictory evidence awaiting human review.

### Investigation state machine

```text
detected -> evidence_gathering -> hypothesis_generated -> human_review
         -> validated -> action_required -> submitted_or_monitored -> resolved
```

Additional terminal states: `explained_legitimate`, `not_actionable`, `written_off_with_approval`.

---

## Open-source vs. managed service

The **Apache-2.0 open-source core** is built to be independently useful. We do not artificially cripple matching, invariants, or local reporting.

| Layer | Open Source (Apache-2.0) | Managed Service (Commercial) |
| :--- | :--- | :--- |
| Canonical event schema | Included | Uses OSS core |
| CSV parsers & normalisation | Included | Custom adapters as needed |
| Deterministic reconciliation & invariants | Included | Operated for you |
| Exception framework & synthetic dataset | Included | Extended with client history |
| CLI & local dashboard | Included | Hosted multi-tenant option |
| Human investigation & QA | Self-operated | Included with SLA |
| Scheduled ingestion & weekly owner reports | DIY | Included |
| Multi-client workflows for accounting firms | — | White-label partner option |

> **The distinction:** Open source gives you the machinery. The managed service takes responsibility for operating it, reviewing exceptions with qualified domain support, and delivering ongoing financial clarity.

---

## Repository docs

- [Website Architecture & Messaging](docs/strategy/website-architecture-and-messaging.md)
- [Homepage Copy & Wireframe](docs/marketing/homepage.md)
- [Amazon India Landing Page](docs/marketing/amazon-india-landing-page.md)
- [Lead Magnet Spec: Marketplace Settlement Health Check](docs/marketing/lead-magnet-settlement-health-check.md)

---

## How to contribute

High-leverage contributions come from **domain reality**, not generic features:

- Add a real-world (redacted/synthetic) Amazon India settlement edge case fixture.
- Document a known platform report quirk or fee deduction pattern.
- Improve a reconciliation invariant or exception classification rule.
- Design or review a CSV parser for Shopify or Flipkart (post-MVP).

See upcoming `CONTRIBUTING.md` once the core schema lands.

---

## License

Apache-2.0 (see `LICENSE` when added alongside initial code release).

<p align="center">
  <img src="assets/logo.svg" alt="PayoutOS 3D logo" width="128" height="128" />
</p>

<p align="center">
  <img src="assets/banner.svg" alt="PayoutOS — Open-source marketplace settlement reconciliation and financial investigation engine for Amazon India sellers" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-0f172a?style=flat-square" alt="Apache-2.0 License" /></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-1e293b?style=flat-square&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/arithmetic-Decimal%20only-059669?style=flat-square" alt="Decimal arithmetic only" />
  <img src="https://img.shields.io/badge/privacy-local--first-0f172a?style=flat-square" alt="Local-first, zero external LLM calls" />
  <img src="https://img.shields.io/badge/typing-mypy%20--strict-059669?style=flat-square" alt="mypy strict" />
  <img src="https://img.shields.io/badge/tests-72%20passing-10b981?style=flat-square" alt="72 tests passing" />
</p>

<p align="center">
  <strong>Know what you earned, what you should have received, what actually reached your bank, and what still needs investigation.</strong>
</p>

<p align="center">
  <a href="#for-business-owners--accountants">For Business Owners</a> &middot;
  <a href="#end-to-end-demo--screen-gallery">Demo &amp; Screenshots</a> &middot;
  <a href="#opt-in-ai-owner-brief-live-sarvam-ai-proof">Opt-In AI Brief</a> &middot;
  <a href="#quickstart-for-developers">For Developers</a> &middot;
  <a href="#what-payoutos-does-not-do">Boundaries</a>
</p>

---

**PayoutOS** is an open-source, local-first **Amazon India settlement reconciliation and financial investigation engine**. It reconciles marketplace settlement reports, orders, and bank statement CSVs using deterministic `Decimal` arithmetic—turning unexplained payout differences into **evidence-backed investigation cases** with source-row traceability.

> [!NOTE]
> **Status (v0.1 MVP):** Working CLI, canonical event schema, SQLite audit log, staged deterministic matcher, owner-friendly HTML reports for both reconciliation and health check, optional opt-in Sarvam AI owner brief (`--allow-external-llm`), synthetic Amazon India dataset, and 72 automated tests. CSV/TSV column aliases currently target documented settlement conventions and **synthetic fixtures**—**not validated on real Indian Seller Central exports**.

---

## Choose Your Path

| I am a... | Start here | What you get |
| :--- | :--- | :--- |
| **Business Owner / Accountant** | [Owner Guide](#for-business-owners--accountants) | Plain-English summary of expected vs. received cash, why sales ≠ bank deposits, and what needs review |
| **Developer / Technical Reviewer** | [Developer Quickstart](#quickstart-for-developers) | Local-first Python 3.12 + SQLite CLI, strict `Decimal` invariants, Mermaid diagrams, and 72 tests |

---

## For Business Owners & Accountants

You don't need to know Python to understand what PayoutOS produces:

1. **You export three standard CSVs** — Amazon India settlement report, orders report, and bank statement.
2. **PayoutOS checks every rupee deterministically** — exact math, zero guessing, no passwords or Seller Central logins required.
3. **You get one plain-English report** showing:
   - What Amazon settlements say you should receive.
   - What actually reached your bank account.
   - What is **matched with evidence**.
   - What still **needs human review** (timing cutoffs, reserves, cross-period refunds, duplicates, or possible fee variances).
4. **Your accountant stays in control** — PayoutOS never edits your books, files taxes, or submits disputes on your behalf.

### Opt-In AI Owner Brief (Live Sarvam AI Proof)

Core reconciliation **never** sends financial data to an external LLM. When a reviewer explicitly passes `--allow-external-llm` (which sends bounded case facts **including order IDs**, no raw CSVs) with a local `SARVAM_API_KEY` in `.env`, PayoutOS can ask **Sarvam AI (`sarvam-105b`)** to rewrite a single deterministic investigation case into structured plain English (`Verified facts`, `Unverified hypotheses`, `Missing evidence`, `Suggested next step`) validated by `brief_harness_v1.0`. Free-text safety checks are **best-effort pattern matching** and can be bypassed by rewording; leave this option off for real seller data unless explicitly reviewed.

<p align="center">
  <img src="assets/screenshots/llm-brief-proof.png" alt="Live Sarvam AI sarvam-105b output validated by brief_harness_v1.0 explaining synthetic case CASE-3f1f4b-007 with INR 4850.00 variance and amazon_settlement.csv:15 citation" width="100%" />
</p>

```bash
# Opt-in only (reads SARVAM_API_KEY from environment or local .env; never logs the key)
uv run payoutos cases explain \
  --workspace ./payoutos.db \
  --case-id <CASE_ID> \
  --allow-external-llm \
  --out ./reports/case_brief.json
```

---

## End-to-End Demo & Screen Gallery

> **Scope note:** PayoutOS v0.1 is a **local-first CLI + SQLite + static report engine**. There is deliberately no HTTP API server, Mockoon mock server, or separate frontend web app in Phase 1 (see [frozen Phase 1 decisions](docs/strategy/clarifying-questions.md)). Every visual below is captured from real CLI runs against the built-in **synthetic Amazon India demo dataset**.

### Animated E2E walkthrough (`generate-synthetic → health-check → reconcile → cases list → SQLite audit_log → HTML report`)

<p align="center">
  <img src="assets/demo-e2e.gif" alt="PayoutOS animated end-to-end walkthrough running on synthetic Amazon India data" width="100%" />
</p>

### HTML reconciliation report (summary)

<p align="center">
  <img src="assets/screenshots/report-summary.png" alt="PayoutOS HTML reconciliation report summary showing expected settlement INR 37222.00, matched payouts INR 32550.00, unexplained variance INR 4672.00, and matched settlement table" width="100%" />
</p>

<details>
  <summary><strong>View full-page HTML report (includes Exception &amp; Investigation Register)</strong></summary>
  <br />
  <p align="center">
    <img src="assets/screenshots/report-full.png" alt="Full PayoutOS reconciliation report with matched settlement payouts and evidence-backed exception register" width="100%" />
  </p>
</details>

<details>
  <summary><strong>View CLI end-to-end execution log</strong></summary>
  <br />
  <p align="center">
    <img src="assets/screenshots/cli-e2e.png" alt="PayoutOS CLI end-to-end execution output on synthetic Amazon India dataset" width="100%" />
  </p>
</details>

<details>
  <summary><strong>View Marketplace Settlement Health Check (owner-friendly HTML)</strong></summary>
  <br />
  <p align="center">
    <img src="assets/screenshots/health-check.png" alt="PayoutOS Marketplace Settlement Health Check HTML report scoring synthetic dataset 74/100" width="100%" />
  </p>
</details>

<details>
  <summary><strong>View SQLite workspace &amp; append-only audit log</strong></summary>
  <br />
  <p align="center">
    <img src="assets/screenshots/audit-log.png" alt="SQLite source_files and audit_log tables populated by payoutos reconcile" width="100%" />
  </p>
</details>

<details>
  <summary><strong>View machine-readable JSON summary output</strong></summary>
  <br />
  <p align="center">
    <img src="assets/screenshots/json-output.png" alt="PayoutOS reconciliation_summary.json output preview" width="100%" />
  </p>
</details>

---

## 1. What business problem does this solve?

Every month, Indian Amazon sellers and their accountants deal with the same payout discrepancy problem:

- **Gross sales ≠ bank deposits** — orders are recorded before payouts settle.
- **Fees & deductions** — referral fees, closing fees, FBA/Easy Ship charges, ads, and TCS/TDS reduce net settlement.
- **Cross-period refunds** — a refund posted in one cycle often belongs to an order sold weeks earlier.
- **Reserves** — withheld funds reduce today's payout and release in a later cycle.
- **Split & combined bank deposits** — one bank credit can bundle multiple settlements, or one settlement can split across transfers.

Most reconciliation spreadsheets stop at dumping **unmatched rows**. PayoutOS moves from **Data → Difference → Explanation → Evidence → Decision → Resolution**, preserving exact source file and row references for every finding.

---

## 2. What input files does it support?

All three adapters auto-detect **comma-delimited (`.csv`) or tab-delimited (`.tsv`)** input from the header line and produce identical canonical events. Unrecognised or rule-conflicting settlement rows are never silently guessed as `ADJUSTMENT`—they classify as `EventType.UNCLASSIFIED` and raise a `human_review` case with `file:row` evidence.

| Input CSV / TSV | Purpose | Status |
| :--- | :--- | :--- |
| **Amazon India Settlement Report** | Credits (including positive `Order`/`ItemPrice`/`Shipping`), refunds (`Refund` + `ItemPrice` or `ItemFees` `Commission`/`RefundCommission`), fees, fulfilment charges, ads, tax deductions, `reimbursement`, `promotion_discount`, `subscription_fee`, reserves, and `unclassified` rows routed to `human_review` | Supported (synthetic/documented v2 schema; real Indian exports untested) |
| **Amazon India Orders Report** | Order lifecycle context & cross-period refund linking (informational; never double-counted) | Supported |
| **Bank Statement CSV / TSV** | Actual bank credits/debits (single signed `amount` column **or** split `credit`/`debit`) | Supported |
| **Returns / Refunds Report** | Dedicated returns export adapter | Planned (P1) |

Post-MVP roadmap: **Shopify** (P1), **Flipkart** (P1).

---

## 3. What output does it generate?

Every `payoutos reconcile` run writes four auditable artifacts locally:

1. **`reconciliation_report.html`** — Autoescaped (XSS-safe) shareable report with summary cards, scope notice, matched payouts, and exception register.
2. **`reconciliation_report.md`** — Clean Markdown summary for Git, Notion, or finance review notes.
3. **`reconciliation_summary.json`** — Machine-readable summary, matches, relationship links, cases, and import errors.
4. **`exception_register.csv`** — Spreadsheet-safe (formula-injection protected) register sorted by deterministic priority score.

Plus a local SQLite workspace (`payoutos.db`, WAL mode) with SHA-256 file fingerprinting, `UNIQUE(idempotency_key)` deduplication, and an append-only `audit_log`.

---

## 4. Can I run it locally?

**Yes — 100% local-first, zero external LLM calls, zero network access required after install.**

### Quickstart for developers (local-first)

```bash
# Prerequisites: Python 3.12+ and uv
uv sync --python 3.12 --dev

# 1. Generate clearly labelled synthetic Amazon India CSVs + ground_truth.json
uv run payoutos generate-synthetic --out ./data/synthetic

# 2. Validate headers, dates, currencies (INR), and Decimal amounts
uv run payoutos validate \
  --settlement ./data/synthetic/amazon_settlement.csv \
  --orders ./data/synthetic/amazon_orders.csv \
  --bank ./data/synthetic/bank_statement.csv

# 3. Run read-only Marketplace Settlement Health Check (0-100 rubric; .html or .md)
uv run payoutos health-check \
  --settlement ./data/synthetic/amazon_settlement.csv \
  --orders ./data/synthetic/amazon_orders.csv \
  --bank ./data/synthetic/bank_statement.csv \
  --out ./reports/health_check.html

# 4. Run full deterministic reconciliation + MD/HTML/JSON/CSV reports
uv run payoutos reconcile \
  --settlement ./data/synthetic/amazon_settlement.csv \
  --orders ./data/synthetic/amazon_orders.csv \
  --bank ./data/synthetic/bank_statement.csv \
  --output ./reports \
  --workspace ./payoutos.db \
  --period 2026-12-demo \
  --as-of 2026-12-16

# 5. Inspect open investigation cases and record a human decision
uv run payoutos cases list --workspace ./payoutos.db
uv run payoutos summary --workspace ./payoutos.db
```

### Example CLI output (synthetic demo)

```text
Run complete: run_2c17f8b77d (period: 2026-12-synthetic-demo)
  Events:      32 (dups skipped: 1, errors: 1)
  Expected:    INR 37222.00
  Bank total:  INR 34772.00
  Matched:     INR 32550.00 across 7 payout match(es)
  Unexplained: INR 4672.00
  Exceptions:  9
  Reports:     ./reports/reconciliation_report.md, ./reports/reconciliation_report.html
```

*(Here, `INR 4,672.00` consists of two ambiguous identical `₹1,111.00` settlements intentionally refused auto-match plus one `₹2,450.00` timing cutoff awaiting deposit. It is **not** labelled as money owed.)*

---

## 5. What does PayoutOS NOT do?

To keep financial integrity and liability boundaries crystal clear, PayoutOS explicitly does **not**:

- Replace accounting software (Tally, Zoho Books, QuickBooks, etc.).
- Produce tax returns or provide GST/tax advisory.
- Make autonomous accounting entries or write to your ledger automatically.
- Submit marketplace dispute claims without explicit human approval.
- Treat an unexplained variance as guaranteed recoverable money or money owed.
- Silently force ambiguous transaction matches.
- Use LLMs to modify financial amounts or send your CSVs to external APIs.

---

## How it works

### Deterministic reconciliation pipeline

```mermaid
flowchart LR
    A["CSV Exports<br/>(Settlement · Orders · Bank)"] --> B["SHA-256 Fingerprinter<br/>& Schema Validator"]
    B --> C["Versioned Adapters<br/>(Decimal + Row Provenance)"]
    C --> D["Canonical Events<br/>(SQLite + Audit Log)"]
    D --> E["Financial Invariants<br/>& Health Check (0–100)"]
    D --> F["Staged Matcher<br/>(Stages 1–6)"]
    F --> G["Exception Classifier<br/>& Investigation Cases"]
    G --> H["Human CLI Review<br/>(Guarded Transitions)"]
    E --> I["Reports<br/>(HTML · MD · JSON · CSV)"]
    H --> I
```

### Staged matching (zero silent guesses)

| Stage | Method | Guardrail |
| :--- | :--- | :--- |
| 1 | `exact_external_ref` | Matching UTR/payout ref **and** exact total equality; conflicts escalate |
| 2 | `exact_transaction_id` | Whole-token `settlement_id` in bank narration, exact amount, **and** `bank_date >= start_date` |
| 3 | `exact_amount_and_date` | Unique 1:1 exact amount and expected deposit date only |
| 4 | `amount_with_date_window` | Unique 1:1 within configurable `payout_lag_days` |
| 5 | `split_or_combined_payout` | Bounded subset-sum (`N:1` combined, `1:N` split); **refused** if competing candidates exist |
| 6 | `rule_relationship_inference` | Explanatory links (`refund -> order`, `reserve_release -> reserve_withheld` FIFO) |
| 7 | `human_review` | Everything ambiguous or unmatched becomes an evidence-linked `InvestigationCase` |

### Investigation case lifecycle

```mermaid
stateDiagram-v2
    [*] --> detected
    detected --> evidence_gathering
    evidence_gathering --> hypothesis_generated
    hypothesis_generated --> human_review
    human_review --> validated
    human_review --> explained_legitimate
    human_review --> not_actionable
    human_review --> written_off_with_approval
    human_review --> evidence_gathering
    validated --> action_required
    action_required --> submitted_or_monitored
    submitted_or_monitored --> resolved
    submitted_or_monitored --> not_actionable
    submitted_or_monitored --> written_off_with_approval
```

Any transition into a terminal state requires a non-empty `reviewer`, `reason`, and `evidence_note` recorded in `audit_log`.

---

## Three layers of financial truth

1. **Observed facts** — Immutable records parsed directly from source CSVs (`Decimal` only, verbatim row JSON preserved).
2. **Expected treatment** — Versioned rules for settlement conservation, fee caps, reserves, and payout lag windows.
3. **Investigation hypotheses** — Proposed causes explicitly separated from facts until reviewed by a human or accountant.

---

## Open-source vs. managed service (planned)

The **Apache-2.0 core** is built to be independently useful. The commercial managed service below is **planned** and not yet launched.

| Capability | Open Source (Apache-2.0) | Managed Service (Planned) |
| :--- | :--- | :--- |
| Canonical event schema & Decimal invariants | Included | Uses OSS core |
| CSV / TSV parsers & local SQLite audit trail | Included | Planned: custom adapters as needed |
| Deterministic reconciliation & exception register | Included | Planned: operated for you |
| Synthetic Amazon India dataset & CLI | Included | Planned: extended with client history |
| HTML / Markdown / JSON / CSV reports | Included | Planned: weekly owner reporting |
| Human exception review & QA | Self-operated | Planned |
| Multi-client accounting firm workflows | — | Planned: white-label partner option |

> **The distinction:** Open source gives you the machinery today. The planned managed service will operate it and coordinate exception review.

---

## Development & testing

```bash
uv run pytest               # 72 unit, integration, adversarial & Hypothesis tests
uv run ruff check src tests # Lint & style checks
uv run mypy --strict src    # Strict static type checking
```

---

## Documentation & strategy

- [Technical Implementation Spec (v0.1)](docs/specs/technical-spec-v0.1.md)
- [Website Architecture & Messaging](docs/strategy/website-architecture-and-messaging.md)
- [Amazon India Landing Page Copy](docs/marketing/amazon-india-landing-page.md)
- [Lead Magnet Spec: Marketplace Settlement Health Check](docs/marketing/lead-magnet-settlement-health-check.md)
- [Frozen Phase 1 Decisions](docs/strategy/clarifying-questions.md)

---

## Contributing

The highest-value contributions come from **domain reality**—anonymised settlement fixtures, report quirks, fee rules, and edge-case invariants. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache-2.0 — see [LICENSE](LICENSE).

<p align="center">
  <img src="assets/logo.svg" alt="PayoutOS" width="36" height="36" />
</p>

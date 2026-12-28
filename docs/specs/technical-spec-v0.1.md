# PayoutOS — Technical Implementation Specification (v0.1)

**Status:** Draft ready for implementation  
**Scope:** Deterministic local-first reconciliation engine, synthetic Amazon India dataset generator, exception classification, investigation cases, audit trail, CLI, and HTML/Markdown/JSON reports.  
**Non-goals in v0.1:** No external LLM calls, no live marketplace APIs, no web dashboard/SaaS auth, no accounting software writes, no automated claims, no multi-currency support (`INR` only).

---

## 1. Architecture & Tech Stack

- **Language & Runtime:** Python 3.12+ managed with `uv`
- **Validation & Data Contracts:** Pydantic v2 (`ConfigDict(strict=True, frozen=True)` for canonical immutable records)
- **Arithmetic:** `decimal.Decimal` only (`ROUND_HALF_EVEN` where display rounding is needed; **never** `float` for money)
- **CLI Framework:** Typer (or Click) with explicit exit codes
- **Local Persistence:** SQLite (WAL mode, `FOREIGN KEY` checks ON) per reconciliation workspace — zero external containers required for local-first execution; schema stays clean for future Postgres migration
- **Reporting:** Jinja2 static HTML + Markdown + machine-readable JSON + CSV exception register
- **Logging:** `structlog` (JSON/console structured logging; no raw secrets or PII)
- **Type Checking & Tests:** `mypy --strict`, `pytest`, `hypothesis` (property-based financial invariants)

### Pipeline Architecture

```mermaid
flowchart LR
    A["CSV Imports<br/>(Settlement / Orders / Bank)"] --> B["Fingerprinter &<br/>Schema Validator"]
    B --> C["Versioned Adapters<br/>(Amazon IN v2, Bank CSV)"]
    C --> D["Canonical Financial Events<br/>(SQLite + Audit Log)"]
    D --> E["Financial Invariants<br/>& Health Check Scorer"]
    D --> F["Staged Deterministic<br/>Matcher (Stages 1–6)"]
    F --> G["Exception Classifier &<br/>Investigation Cases"]
    G --> H["CLI Review /<br/>Human Approval Trail"]
    E --> I["Report Generator<br/>(MD / HTML / JSON / CSV)"]
    H --> I
```

### Target Repository Layout

```text
payoutos/
├── pyproject.toml
├── src/payoutos/
│   ├── __init__.py
│   ├── models/
│   │   ├── events.py          # CanonicalFinancialEvent, SourceFile, enums
│   │   ├── reconciliation.py  # MatchRecord, MatchStage, ReconciliationRun
│   │   ├── cases.py           # InvestigationCase, Hypothesis, CaseState, Decision
│   │   └── reports.py         # HealthCheckReport, OwnerSummaryReport
│   ├── storage/
│   │   ├── db.py              # SQLite connection, migrations, WAL, FK enforcement
│   │   └── repositories.py    # Idempotent inserts & audit log writer
│   ├── ingestion/
│   │   ├── fingerprint.py     # SHA-256 file & row fingerprinting
│   │   ├── validator.py       # Schema detection & row-level diagnostics
│   │   └── adapters/
│   │       ├── base.py        # Adapter protocol
│   │       ├── amazon_in_settlement.py
│   │       ├── amazon_in_orders.py
│   │       ├── amazon_in_returns.py
│   │       └── bank_csv.py
│   ├── engine/
│   │   ├── invariants.py      # Decimal balance & conservation checks
│   │   ├── health_check.py    # 0–100 Data-Quality Score rubric
│   │   ├── matcher.py         # Staged deterministic matching (Stages 1–6)
│   │   ├── classifier.py      # Exception taxonomy & priority scoring
│   │   └── state_machine.py   # Investigation case transition guards
│   ├── synthetic/
│   │   └── amazon_in_generator.py  # Seeded CSV generator + ground-truth manifest
│   ├── reporting/
│   │   ├── renderer.py        # Markdown, HTML, JSON, CSV outputs
│   │   └── templates/
│   │       └── owner_report.html.j2
│   └── cli.py                 # Entrypoint: payoutos
└── tests/
    ├── unit/
    ├── integration/
    ├── invariants/            # Hypothesis property tests
    └── fixtures/              # Synthetic & versioned CSV fixtures
```

---

## 2. Canonical Financial Event Schema

Every row parsed from a source CSV becomes an immutable `CanonicalFinancialEvent`. Money is stored as `TEXT` (canonical decimal string) in SQLite and `Decimal` in Python to eliminate floating-point drift.

### Enums

- `SourceSystem`: `amazon_india`, `bank_csv`
- `FileType`: `amazon_in_settlement`, `amazon_in_orders`, `amazon_in_returns`, `bank_statement`
- `EventType`:
  - `order_sale` (informational from Orders report — NOT added to settlement cash twice)
  - `settlement_credit` (item price / shipping credit settled)
  - `refund_reversal` (refund / chargeback debit in settlement)
  - `marketplace_fee` (referral fee, closing fee, variable closing fee)
  - `fulfilment_shipping_fee` (FBA, Easy Ship, weight handling, pick & pack, storage)
  - `advertising_deduction` (Sponsored Ads / promotions deducted in settlement)
  - `tax_deduction` (TCS, TDS, GST on fees)
  - `reserve_withheld` (negative cash impact)
  - `reserve_release` (positive cash impact)
  - `adjustment` (reimbursements, other documented marketplace adjustments)
  - `settlement_transfer` (Amazon payout transfer line item)
  - `bank_deposit` (actual credit on bank statement)
  - `bank_debit` (rare bank reversal / chargeback debit)
- `ReconciliationStatus`: `unreconciled`, `matched`, `exception`, `ignored_informational`

### Event Fields

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `event_id` | `str` (ULID/UUIDv7 or deterministic hash) | Yes | Unique immutable event ID |
| `idempotency_key` | `str` (SHA-256) | Yes | Hash of `(source_file_type, canonical_natural_key)` preventing duplicate ingestion across re-imports |
| `source_system` | `SourceSystem` | Yes | Origin system |
| `source_file_id` | `str` | Yes | Foreign key to `source_files.file_id` |
| `source_row_number` | `int` (≥ 1) | Yes | 1-indexed row number in original CSV (header = row 1, first data row = row 2) |
| `event_type` | `EventType` | Yes | Canonical category |
| `external_reference` | `str \| None` | No | UTR / settlement transfer ref / bank narration ref |
| `order_id` | `str \| None` | No | Marketplace order ID (e.g., `402-1234567-8901234`) |
| `settlement_id` | `str \| None` | No | Marketplace settlement batch ID |
| `transaction_id` | `str \| None` | No | Marketplace line-item transaction ID |
| `event_date` | `date` | Yes | Effective financial date from source |
| `posted_date` | `date \| None` | No | Settlement posting date if separate |
| `amount` | `Decimal` | Yes | Signed INR amount (`+` inflow / credit, `-` outflow / debit) |
| `currency` | `Literal["INR"]` | Yes | Fixed to `INR` in v0.1 |
| `description` | `str` | Yes | Original unmodified description |
| `status` | `ReconciliationStatus` | Yes | Current status within a run |
| `raw_payload_json` | `str` | Yes | Verbatim JSON copy of source CSV row for 100% traceability |

---

## 3. SQLite Database Schema (Core Tables)

1. **`reconciliation_periods`** — `period_id`, `label`, `start_date`, `end_date`, `payout_lag_days` (default `5`), `created_at`.
2. **`source_files`** — `file_id`, `period_id`, `file_type`, `adapter_version`, `original_filename`, `sha256_hash` (UNIQUE per period to prevent duplicate file imports), `row_count`, `valid_row_count`, `invalid_row_count`, `imported_at`, `status`.
3. **`import_errors`** — `error_id`, `file_id`, `source_row_number`, `error_code`, `message`, `raw_row_json`.
4. **`financial_events`** — all canonical event columns above; `UNIQUE(idempotency_key)` guarantees reprocessing produces zero duplicates.
5. **`reconciliation_runs`** — `run_id`, `period_id`, `rule_version`, `started_at`, `finished_at`, `status`, `summary_json`.
6. **`match_records`** — `match_id`, `run_id`, `match_stage` (1–6), `confidence` (`exact` \| `high` \| `rule_inferred`), `method_name`, `expected_amount`, `matched_amount`, `amount_variance`, `date_variance_days`, `applied_rule`, `created_at`.
7. **`match_members`** — `match_id`, `event_id`, `role` (`source_expected` \| `bank_actual` \| `order_link`). Enables clean `1:1`, `N:1` (combined deposit), and `1:N` (split payout) relationships.
8. **`investigation_cases`** — `case_id`, `run_id`, `classification`, `state`, `amount_at_issue`, `priority_score`, `age_days`, `title`, `summary`, `created_at`, `updated_at`.
9. **`case_evidence_links`** — `case_id`, `event_id`, `evidence_role` (`primary` \| `supporting` \| `contradictory`).
10. **`case_hypotheses`** — `hypothesis_id`, `case_id`, `classification`, `explanation`, `evidence_strength` (`low` \| `medium` \| `high`), `rule_id`.
11. **`case_decisions`** — `decision_id`, `case_id`, `reviewer`, `previous_state`, `new_state`, `reason`, `evidence_note`, `decided_at`.
12. **`audit_log`** — append-only log: `audit_id`, `actor`, `action`, `entity_type`, `entity_id`, `before_json`, `after_json`, `occurred_at`.

---

## 4. Source CSV Adapters & Idempotency

### Supported Adapters (v0.1)

| Adapter | Expected key columns (configurable aliases) | Notes |
| :--- | :--- | :--- |
| `amazon_in_settlement` (v2 flat file) | `settlement-id`, `settlement-start-date`, `settlement-end-date`, `deposit-date`, `total-amount`, `currency`, `transaction-type`, `order-id`, `amount-type`, `amount-description`, `amount`, `posted-date` | Preserves raw row; parses Indian/ISO dates explicitly; flags unknown `amount-type` as `adjustment` with warning |
| `amazon_in_orders` | `amazon-order-id`, `purchase-date`, `order-status`, `item-price`, `currency`, `fulfillment-channel` | Informational lifecycle link; prevents double counting sales against settlements |
| `amazon_in_returns` (optional) | `order-id`, `return-date`, `refund-amount`, `reason` | Links cross-period refunds back to original order |
| `bank_csv` | Configurable column mapping (`date`, `description`/`narration`, `credit`, `debit`, `reference`/`utr`, `balance`) | Supports single signed `amount` column or split `credit`/`debit` columns |

### Idempotency Rules

1. **Same file re-imported** → detected via `sha256_hash`; skipped safely with `[INFO]` warning, zero new rows.
2. **Overlapping export containing previously seen rows** → detected via `idempotency_key` (`UNIQUE` index); existing event kept, duplicate occurrence logged as a diagnostic warning.
3. **Malformed rows** → never abort atomically corrupted state; valid transaction inside a single DB transaction records either the entire valid import + `import_errors` list, or rolls back cleanly on fatal schema failure.
4. **Rerunning reconciliation** → creates a new `run_id` without duplicating `financial_events`.

---

## 5. Core Financial Invariants

Every reconciliation run must verify and report these deterministic invariants (all `Decimal`, tolerance `₹0.00` unless rounding rule explicitly configured):

1. **Conservation of settlement components** (per `settlement_id`):
   ```text
   expected_settlement =
       sum(settlement_credit)
     + sum(refund_reversal)          # negative
     + sum(marketplace_fee)          # negative
     + sum(fulfilment_shipping_fee)  # negative
     + sum(advertising_deduction)    # negative
     + sum(tax_deduction)            # negative
     + sum(adjustment)               # signed
     + sum(reserve_withheld)         # negative
     + sum(reserve_release)          # positive
   ```
   If the settlement file reports a header `total-amount`, assert `expected_settlement == reported_total_amount`. Any mismatch raises an explicit `settlement_internal_variance` exception.

2. **Bank reconciliation equation** (per period):
   ```text
   unexplained_bank_variance =
       expected_bank_receipts
     - matched_actual_bank_receipts
   ```
   Note: `expected_bank_receipts` is derived from `settlement_transfer` / `expected_settlement`, **never** from gross order sales.

3. **Zero double-matching:** Each `bank_deposit` amount allocated across `match_members` must satisfy `sum(allocated_amount) <= abs(bank_deposit.amount)`. Each settlement event may belong to at most one active payout match per run.

4. **100% traceability:** Every `match_record` and every `investigation_case` must link to `>= 1` `financial_events` row with valid `source_file_id` and `source_row_number`.

---

## 6. Staged Deterministic Matching Algorithm

Execute stages strictly in order. Once an event is matched, remove it from the remaining unmatched pool. **Never silently force an ambiguous match.**

| Stage | Name | Match rule | Ambiguity guard |
| :--- | :--- | :--- | :--- |
| 1 | `exact_external_ref` | Settlement `external_reference` (UTR/payout ref) == Bank `external_reference` AND `sum(expected) == sum(bank)` | If >1 distinct group shares ref with mismatching totals → escalate to Stage 7 |
| 2 | `exact_transaction_id` | Settlement `transaction_id` or `settlement_id` appears verbatim in Bank narration AND exact amount equality | Must be unique 1:1 candidate |
| 3 | `exact_amount_and_date` | Exact `amount` AND `bank.event_date == settlement.expected_date` | If >1 unmatched candidate has identical `(amount, date)` → **do NOT auto-match**; send to Stage 7 |
| 4 | `amount_with_date_window` | Exact `amount` AND `0 <= (bank.event_date - settlement.expected_date) <= payout_lag_days` (default `5`) | Unique candidate only; multiple candidates → Stage 7 |
| 5 | `split_or_combined_payout` | Bounded subset-sum: (a) **Combined (N:1):** 2–10 unmatched settlements sharing window sum exactly to 1 bank deposit; (b) **Split (1:N):** 1 settlement equals sum of 2–5 bank deposits within window | Only accept if **exactly one** subset solution exists within window; multiple valid combinations → Stage 7 |
| 6 | `rule_relationship_inference` | Deterministic fee/reserve/refund linking: link `refund_reversal` to prior `order_sale`, link `reserve_release` to prior `reserve_withheld` FIFO/by ref | Creates `rule_inferred` link for explanation; never fabricates bank cash match |
| 7 | `human_review` | All remaining unmatched events become `investigation_cases` with candidate evidence attached | Requires human decision via CLI review |

---

## 7. Exception Classification, Priority & State Machine

### Discrepancy Taxonomy

- `timing_difference` (settlement date inside/near boundary, bank window not elapsed)
- `reserve_withheld`
- `reserve_release`
- `refund_adjustment` (cross-period refund tied to older order)
- `fee_discrepancy` (actual fee differs from configured versioned fee rule)
- `missing_event` (e.g., settlement references order missing from orders CSV)
- `duplicate_event` (matching natural key/near-duplicate pattern flagged for check)
- `bank_mismatch` (unmatched bank deposit or split/combined ambiguity)
- `possible_incorrect_deduction` (unsupported/unexpected debit requiring human verification)
- `settlement_internal_variance` (header total ≠ sum of lines)
- `unclassified`

### Priority Score (Ranking Aid Only)

```text
PriorityScore = abs(amount_at_issue) * evidence_strength_weight * time_sensitivity_weight
```

- `evidence_strength_weight`: `high=1.0`, `medium=0.7`, `low=0.4`
- `time_sensitivity_weight`: `age_days >= 30 -> 1.5`, `15..29 -> 1.2`, `< 15 -> 1.0`
- Also track recurring small-value patterns grouped by `(event_type, description)` so `500 × ₹100` surfaces above trivial noise.

### Investigation State Machine

Valid transitions:

```text
detected -> evidence_gathering -> hypothesis_generated -> human_review
human_review -> validated | explained_legitimate | not_actionable | written_off_with_approval | evidence_gathering
validated -> action_required
action_required -> submitted_or_monitored
submitted_or_monitored -> resolved | not_actionable | written_off_with_approval
```

**Hard guard:** Any transition to `resolved`, `explained_legitimate`, `not_actionable`, or `written_off_with_approval` **must** record non-empty `reviewer`, `reason`, and `evidence_note` (or linked evidence). No case may jump directly from `detected` to `resolved`.

---

## 8. Health Check Data-Quality Score (0–100)

| Dimension | Max | Deterministic rule |
| :--- | :--- | :--- |
| Schema completeness | 25 | Proportional to required columns detected across settlement + bank files |
| Row parse integrity | 20 | `round(20 * valid_rows / total_rows)` |
| Period overlap | 20 | 20 if bank end ≥ settlement end + `payout_lag_days`, scaled down linearly for shortfall |
| Duplicate hygiene | 15 | Start at 15; `-5` per duplicate file hash or duplicate natural key detected (floor 0) |
| Traceability | 20 | 20 if settlement component sums equal header total; proportional/0 on mismatch |

Bands: `85–100` Ready · `60–84` Usable with warnings · `< 60` Fix source exports first.

---

## 9. CLI Contract (v0.1)

```bash
# 1. Generate realistic synthetic Amazon India CSVs + ground_truth.json
payoutos generate-synthetic --out ./data/synthetic --seed 42

# 2. Run read-only Data-Quality & Variance Snapshot
payoutos health-check \
  --settlement ./data/synthetic/amazon_settlement.csv \
  --bank ./data/synthetic/bank_statement.csv \
  --orders ./data/synthetic/amazon_orders.csv \
  --out ./out/health_check.md

# 3. Run full deterministic reconciliation into SQLite + reports
payoutos reconcile \
  --workspace ./workspace.db \
  --period "2026-12-cycle-1" \
  --settlement ./data/synthetic/amazon_settlement.csv \
  --orders ./data/synthetic/amazon_orders.csv \
  --bank ./data/synthetic/bank_statement.csv \
  --out ./out/cycle-1

# 4. List open investigation cases sorted by priority
payoutos cases list --workspace ./workspace.db --state human_review

# 5. Record a human decision with required reason (writes audit_log)
payoutos cases decide \
  --workspace ./workspace.db \
  --case-id CASE-001 \
  --to-state explained_legitimate \
  --reviewer "owner" \
  --reason "Verified timing cutoff; deposit arrived 2 days later"

# 6. Re-render Owner Summary (Markdown, HTML, JSON, CSV)
payoutos report --workspace ./workspace.db --run-id latest --out ./out/cycle-1
```

---

## 10. Synthetic Amazon India Dataset & Ground-Truth Scenarios

`amazon_in_generator.py --seed 42` must produce realistic CSVs plus `ground_truth.json` covering **all** of these planted edge cases:

1. Normal exact-match settlement → bank deposit (Stage 1 & Stage 2).
2. Exact amount with 3-day payout lag (Stage 4).
3. Combined bank deposit covering 2 settlement batches (Stage 5, N:1).
4. Split bank payout where 1 settlement arrives across 2 bank credits (Stage 5, 1:N).
5. Ambiguous duplicate-amount deposits on same day (**must NOT auto-match**; sent to Stage 7).
6. Cross-period refund belonging to a prior-period order.
7. Reserve withheld in cycle 1 and released in cycle 2.
8. Seeded duplicate transaction row (must be flagged by idempotency key).
9. Planted fee discrepancy (e.g., `₹4,850.00` variance vs. rule v1.0) becoming a `human_review` case.
10. Settlement timing cutoff where payout hasn't hit the bank yet (`timing_difference`).
11. Small recurring fee overcharge (e.g., `₹50 × 20` orders) testing pattern aggregation.
12. Malformed row in CSV (missing amount/bad date) testing graceful error logging.

---

## 11. Testing & Acceptance Criteria

- **100%** financial arithmetic invariants pass on synthetic runs (`Decimal` only, zero `float` in financial models).
- **100%** source traceability (every match & case links to valid `source_file_id` + `source_row_number`).
- **100%** duplicate detection on seeded duplicate files & rows.
- **≥ 95%** auto-match rate on eligible unambiguous synthetic cases.
- **0** false automatic matches on seeded ambiguous cases.
- **Property-based tests (`hypothesis`):** random valid settlement components always conserve `expected_settlement`; random shuffling of input rows yields identical reconciliation totals and match outcomes.
- **Idempotency test:** running `reconcile` twice on identical CSVs produces identical event counts and zero duplicates.
- **`mypy --strict src/`** and **`pytest`** pass cleanly with zero warnings/errors.

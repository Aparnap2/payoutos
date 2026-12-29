# PayoutOS — Financial Systems Engineering Standards

> **Core Principle:** A financial agent must never confuse a plausible explanation with a verified financial fact.

This document is the permanent release-blocker engineering standard for every developer and AI coding agent working on PayoutOS.

---

## 1. Financial Data Integrity

- Use `decimal.Decimal` — never `float` — for monetary amounts.
- Never silently round financial amounts; define currency precision explicitly.
- Store currency with every monetary amount (`INR` in v0.1).
- Never add or compare different currencies without explicit conversion.
- Original source records are **immutable**. Corrections create new records or explicit adjustments.
- Keep calculated amounts separate from source amounts.
- Handle negative amounts, refunds, reversals, adjustments, and zero-value rows properly.
- Never silently drop malformed financial records.
- Every financial total must be reproducible from original source records.

## 2. Data Provenance & Audit Trail

Every financial record and outcome must answer:
- Which source file (`original_filename`, `sha256_hash`) and row (`source_row_number`) produced it?
- When was it imported (`imported_at`) and under which `adapter_version` / `rule_version` / `run_id`?
- Which events contributed to a match or exception?
- Who reviewed or approved a terminal outcome (`reviewer`, `reason`, `evidence_note`, `decided_at`)?

## 3. Reconciliation Correctness

- Prefer exact identifier matches (`UTR`, `settlement_id`) before amount/date heuristics.
- Keep date-window tolerances explicit and configurable (`payout_lag_days`).
- Support split (`1:N`) and combined (`N:1`) payouts **only** when the subset match is unique and no competing candidate exists in the window.
- Never force ambiguous matches to make a reconciliation balance.
- Never equate an unexplained difference with proof of an incorrect deduction or money owed.

## 4. Accounting & Financial Concept Boundaries

| Concept | Must NOT be confused with |
| :--- | :--- |
| Order value | Bank deposit |
| Gross sales | Net settlement |
| Marketplace fees | Refunds |
| Tax withholding (TCS/TDS) | Marketplace commission |
| Reserve withheld | Permanent deduction |
| Refund initiated | Refund settled |
| Settlement generated | Settlement received |
| Unmatched amount | Money owed |
| Identified discrepancy | Recovered money |

## 5. Agentic AI Safety Boundaries

The AI investigates numbers; it **never** becomes the authority over the numbers.

| Operation | Responsible Component |
| :--- | :--- |
| Financial arithmetic & invariants | Deterministic Python (`Decimal`) |
| Transaction matching | Deterministic engine |
| Duplicate detection | Deterministic SHA-256 / idempotency keys |
| Exception identification | Deterministic rules + source evidence |
| Plain-English brief / hypotheses | AI (optional, **opt-in**, read-only, Pydantic-validated) |
| Financial validation & dispute approval | Human |

Mandatory runtime controls enforced by `src/payoutos/investigation/harness.py`:
- Strict Pydantic v2 schema (`StructuredBriefPayload`, `extra="forbid"`) validated on every LLM output.
- Deterministic rejection if the structured `case_id`, `amount_at_issue`, or `currency` disagrees with the case, or if `cited_evidence_refs` includes any ref not in `case.evidence_links`.
- Free-text checks for ungrounded amounts, order IDs, `file:row` refs, and forbidden phrases (recovery claims, `"you are owed"`, `"must refund"`, GST/tax-credit advice) are **best-effort pattern matching that can be bypassed** by rewording (e.g., spelled-out amounts or unpatterned IDs). They do not replace human review.
- Untrusted CSV text is JSON-escaped (`<` / `>`) and wrapped inside `<untrusted_case_data>` boundaries to reduce prompt-injection risk.
- Prompt version (`PROMPT_VERSION`) and model ID persisted on every brief.

---

## PR Financial Safety Gate (25-Point Checklist)

### Financial Integrity
- [ ] All financial arithmetic uses `Decimal`
- [ ] Currency and rounding rules are explicit
- [ ] No silent data loss or duplicate counting
- [ ] All totals have reproducible source evidence
- [ ] Ambiguous matches remain unresolved

### Reconciliation
- [ ] Split and combined payouts tested
- [ ] Refunds, reversals, and reserves tested
- [ ] Cross-period differences tested
- [ ] Matching rules are deterministic
- [ ] No unsupported recovery claims

### AI Safety
- [ ] LLM cannot modify financial source data
- [ ] AI hypotheses are separated from verified facts
- [ ] Evidence references are mandatory and verified against source links
- [ ] Human approval gates consequential actions
- [ ] Tool access is restricted, read-only, and logged

### Security & Reliability
- [ ] Sensitive data excluded from Git and logs
- [ ] Input files validated (size, encoding, headers, dates, amounts)
- [ ] Idempotency tested
- [ ] Failures and interrupted runs handled atomically
- [ ] Retention and privacy boundaries documented

### Release Quality
- [ ] Golden synthetic datasets pass
- [ ] Regression tests pass
- [ ] Independent financial-logic review completed
- [ ] Documentation matches actual behaviour
- [ ] End-to-end CLI run verified

> **Note:** Passing software tests does not establish accounting correctness. Have an experienced marketplace accountant validate event definitions, reconciliation equations, and expected outcomes against real, redacted Amazon India exports before treating PayoutOS as production-ready.

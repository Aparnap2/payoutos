# Contributing to PayoutOS

Thank you for helping make marketplace settlement reconciliation transparent and auditable.

## High-impact contributions (domain knowledge welcome!)

You do not need to be a core Python developer to make PayoutOS meaningfully better. The highest-leverage contributions are:

1. **Redacted or synthetic settlement fixtures** — Share anonymised CSV headers and real-world edge cases from Amazon India (never include real customer names, bank account numbers, PAN/GSTIN, or live UTRs).
2. **Platform report quirks** — Open an issue documenting known Amazon India settlement columns, reserve labels, TCS/TDS/GST fee lines, or multi-period refund patterns.
3. **Fee & exception classification rules** — Propose deterministic rules with a clear example and source reference.
4. **Reconciliation invariants** — Suggest mathematical checks or Hypothesis properties that catch false matches or dropped rows.
5. **Post-MVP marketplace adapters** — Design specs or fixtures for Shopify / Flipkart (tracked for Phase 2 after Amazon India pilot validation).

## Development setup

```bash
uv sync --python 3.12 --dev
uv run pytest
uv run ruff check src tests
uv run mypy --strict src
```

## Non-negotiable engineering rules

- **Money is `Decimal` only** — never use `float` for financial calculations.
- **No silent guesses** — ambiguous matches must escalate to `human_review`.
- **No silent drops** — malformed rows must emit an `ImportErrorRecord`.
- **No external LLM calls or network requests** in the core engine.
- **Keep phrasing honest** — use *unexplained variance* / *possible discrepancy* / *requires review*, never claim unverified variances are money owed or recoverable.
- **Escape untrusted CSV input** in HTML (Jinja2 autoescape) and CSV (`_safe_csv_cell`) reports.

## Pull request checklist

- [ ] Added unit or adversarial regression tests for changed behavior.
- [ ] `uv run pytest`, `uv run ruff check src tests`, and `uv run mypy --strict src` all pass.
- [ ] No real financial data, credentials, or secrets committed.
- [ ] Any synthetic data is explicitly labelled as synthetic.

# PayoutOS Architecture

## Design Philosophy

PayoutOS separates **financial truth** from **explanation** and **presentation**:

1. **Observed facts** — Immutable CSV records parsed with `Decimal` arithmetic and row provenance.
2. **Deterministic engine** — Invariants, staged matching (Stages 1–6), classification, and SQLite audit trail.
3. **Optional investigation harness** — Read-only, opt-in AI briefing strictly validated by Pydantic v2 (`StructuredInvestigationBrief`) against the deterministic case facts.
4. **Human review** — Guarded state machine requiring `reviewer`, `reason`, and `evidence_note` before any terminal decision.

```mermaid
flowchart TB
    S["Source CSVs<br/>(Immutable, SHA-256 Fingerprinted)"] --> E["Deterministic Engine<br/>(Decimal Math · Stages 1–6 · Invariants)"]
    E --> D["SQLite Workspace<br/>(events · matches · cases · audit_log)"]
    D --> H["Opt-In Pydantic AI Harness<br/>(Read-Only · Schema & Citation Verified)"]
    D --> R["Human Review<br/>(CLI decisions + Guarded State Machine)"]
    H --> R
    R --> O["Outputs<br/>(HTML · Markdown · JSON · CSV)"]
```

## Module Layout

- `src/payoutos/models/` — Immutable Pydantic v2 strict models (`Decimal`, `INR`).
- `src/payoutos/storage/` — SQLite schema (WAL, FKs), idempotent inserts, append-only `audit_log`.
- `src/payoutos/ingestion/` — SHA-256 fingerprinting, safe CSV/date/Decimal utilities, versioned adapters.
- `src/payoutos/engine/` — `invariants.py`, `matcher.py`, `classifier.py`, `state_machine.py`, `health_check.py`, `service.py`.
- `src/payoutos/investigation/` — `harness.py` (strict Pydantic guardrails) and `sarvam_brief.py` (opt-in Sarvam AI client).
- `src/payoutos/reporting/` — Autoescaped HTML, Markdown, JSON, and formula-safe CSV renderers.
- `src/payoutos/synthetic/` — Seeded Amazon India synthetic dataset generator with ground-truth manifest.
- `src/payoutos/cli.py` — Typer CLI entrypoint (`payoutos`).

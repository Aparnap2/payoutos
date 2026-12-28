# Security & Privacy Policy

## Local-First Security Boundary (v0.1)

- PayoutOS v0.1 runs **100% locally** on your machine using Python and SQLite (`payoutos.db`).
- No Seller Central passwords, banking credentials, or live marketplace APIs are used.
- No financial records leave your machine unless you **explicitly pass `--allow-external-llm`** to `payoutos cases explain`.

## Secrets & Sensitive Data

- `.env` is gitignored. Never commit API keys, PAN/GSTIN, bank account numbers, customer PII, or real seller CSVs to GitHub.
- Application logs and errors must never print API keys or raw sensitive transaction dumps.
- CSV exports neutralize spreadsheet formula injection (`CWE-1236`) via `_safe_csv_cell`.
- HTML reports enable Jinja2 `autoescape=True` to prevent XSS from untrusted CSV descriptions.

## Prompt Injection & AI Safety

- All CSV-derived text sent to an opt-in LLM is isolated inside `<untrusted_case_data>` tags and treated strictly as data, never instructions.
- Every LLM response is validated through the strict Pydantic v2 harness (`src/payoutos/investigation/harness.py`). Invalid schemas, hallucinated evidence refs, altered amounts, or unsupported financial claims are **rejected**.

## File Validation Safeguards

- Regular file check, non-empty check, and 50 MB max CSV file size safeguard (`DEFAULT_MAX_FILE_BYTES`).
- Streaming row-by-row parsing keeps memory bounded.
- Malformed rows are logged in `import_errors` instead of silently dropped.

## Reporting a Vulnerability

Please open a private security advisory on GitHub or contact the maintainers directly—do not post real financial exports or credentials in public issues.

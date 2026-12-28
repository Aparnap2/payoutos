"""SQLite persistence layer for local-first PayoutOS workspaces."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS reconciliation_periods (
    period_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    payout_lag_days INTEGER NOT NULL DEFAULT 5,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_files (
    file_id TEXT PRIMARY KEY,
    period_id TEXT NOT NULL REFERENCES reconciliation_periods(period_id),
    file_type TEXT NOT NULL,
    adapter_version TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    sha256_hash TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    valid_row_count INTEGER NOT NULL,
    invalid_row_count INTEGER NOT NULL,
    duplicate_row_count INTEGER NOT NULL,
    status TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    UNIQUE(period_id, file_type, sha256_hash)
);

CREATE TABLE IF NOT EXISTS import_errors (
    error_id TEXT PRIMARY KEY,
    file_id TEXT NOT NULL REFERENCES source_files(file_id),
    original_filename TEXT NOT NULL,
    source_row_number INTEGER NOT NULL,
    error_code TEXT NOT NULL,
    message TEXT NOT NULL,
    raw_row_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS financial_events (
    event_id TEXT PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    run_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_file_id TEXT NOT NULL REFERENCES source_files(file_id),
    original_filename TEXT NOT NULL,
    source_row_number INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    external_reference TEXT,
    order_id TEXT,
    settlement_id TEXT,
    transaction_id TEXT,
    event_date TEXT NOT NULL,
    posted_date TEXT,
    amount TEXT NOT NULL,
    currency TEXT NOT NULL CHECK(currency = 'INR'),
    description TEXT NOT NULL,
    status TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    reported_total_amount TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_settlement_id ON financial_events(settlement_id);
CREATE INDEX IF NOT EXISTS idx_events_order_id ON financial_events(order_id);
CREATE INDEX IF NOT EXISTS idx_events_type ON financial_events(event_type);

CREATE TABLE IF NOT EXISTS reconciliation_runs (
    run_id TEXT PRIMARY KEY,
    period_id TEXT NOT NULL REFERENCES reconciliation_periods(period_id),
    rule_version TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    summary_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS match_records (
    match_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES reconciliation_runs(run_id),
    stage TEXT NOT NULL,
    confidence TEXT NOT NULL,
    method_name TEXT NOT NULL,
    expected_amount TEXT NOT NULL,
    matched_amount TEXT NOT NULL,
    amount_variance TEXT NOT NULL,
    date_variance_days INTEGER NOT NULL,
    applied_rule TEXT NOT NULL,
    evidence_summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS match_members (
    match_id TEXT NOT NULL REFERENCES match_records(match_id),
    event_id TEXT NOT NULL REFERENCES financial_events(event_id),
    role TEXT NOT NULL,
    allocated_amount TEXT NOT NULL,
    PRIMARY KEY(match_id, event_id, role)
);

CREATE TABLE IF NOT EXISTS investigation_cases (
    case_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES reconciliation_runs(run_id),
    classification TEXT NOT NULL,
    state TEXT NOT NULL,
    amount_at_issue TEXT NOT NULL,
    currency TEXT NOT NULL,
    event_date TEXT NOT NULL,
    age_days INTEGER NOT NULL,
    priority_score TEXT NOT NULL,
    title TEXT NOT NULL,
    explanation TEXT NOT NULL,
    uncertainty_note TEXT NOT NULL,
    recommended_next_step TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS case_evidence_links (
    case_id TEXT NOT NULL REFERENCES investigation_cases(case_id),
    event_id TEXT NOT NULL REFERENCES financial_events(event_id),
    original_filename TEXT NOT NULL,
    source_row_number INTEGER NOT NULL,
    evidence_role TEXT NOT NULL,
    PRIMARY KEY(case_id, event_id, evidence_role)
);

CREATE TABLE IF NOT EXISTS case_hypotheses (
    hypothesis_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES investigation_cases(case_id),
    classification TEXT NOT NULL,
    explanation TEXT NOT NULL,
    evidence_strength TEXT NOT NULL,
    rule_id TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS case_decisions (
    decision_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES investigation_cases(case_id),
    reviewer TEXT NOT NULL,
    previous_state TEXT NOT NULL,
    new_state TEXT NOT NULL,
    reason TEXT NOT NULL,
    evidence_note TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT,
    occurred_at TEXT NOT NULL
);
"""


def connect_workspace(db_path: Path) -> sqlite3.Connection:
    """Open or initialize a local SQLite workspace with WAL and FK enforcement."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_SQL)
    return conn

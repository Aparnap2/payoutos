"""Repository functions for idempotent persistence and append-only auditing."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from payoutos.models import (
    CanonicalFinancialEvent,
    CaseDecision,
    CaseEvidenceLink,
    CaseHypothesis,
    CaseState,
    EventType,
    EvidenceRole,
    EvidenceStrength,
    ExceptionClassification,
    FileType,
    ImportErrorRecord,
    InvestigationCase,
    MatchRecord,
    ReconciliationRunSummary,
    ReconciliationStatus,
    SourceFileRecord,
    SourceSystem,
)
from payoutos.models.events import utc_now


def _new_audit_id() -> str:
    return f"aud_{uuid.uuid4().hex[:12]}"


def ensure_period(
    conn: sqlite3.Connection,
    period_id: str,
    label: str | None = None,
    payout_lag_days: int = 5,
) -> None:
    """Ensure a reconciliation period row exists."""
    conn.execute(
        """
        INSERT OR IGNORE INTO reconciliation_periods (period_id, label, payout_lag_days, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (period_id, label or period_id, payout_lag_days, utc_now().isoformat()),
    )


def find_file_by_hash(
    conn: sqlite3.Connection,
    period_id: str,
    file_type: FileType,
    sha256_hash: str,
) -> str | None:
    """Return existing file_id if identical file was already imported for this period."""
    row = conn.execute(
        """
        SELECT file_id FROM source_files
        WHERE period_id = ? AND file_type = ? AND sha256_hash = ?
        """,
        (period_id, file_type.value, sha256_hash),
    ).fetchone()
    return str(row["file_id"]) if row is not None else None


def save_source_file(conn: sqlite3.Connection, record: SourceFileRecord) -> None:
    """Persist source file metadata and audit entry."""
    conn.execute(
        """
        INSERT INTO source_files (
            file_id, period_id, file_type, adapter_version, original_filename,
            sha256_hash, row_count, valid_row_count, invalid_row_count,
            duplicate_row_count, status, imported_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record.file_id,
            record.period_id,
            record.file_type.value,
            record.adapter_version,
            record.original_filename,
            record.sha256_hash,
            record.row_count,
            record.valid_row_count,
            record.invalid_row_count,
            record.duplicate_row_count,
            record.status.value,
            record.imported_at.isoformat(),
        ),
    )
    append_audit_log(
        conn,
        actor="system",
        action="source_file_imported",
        entity_type="source_file",
        entity_id=record.file_id,
        after_payload={
            "filename": record.original_filename,
            "file_type": record.file_type.value,
            "status": record.status.value,
            "valid_row_count": record.valid_row_count,
            "invalid_row_count": record.invalid_row_count,
            "duplicate_row_count": record.duplicate_row_count,
        },
    )


def save_import_errors(
    conn: sqlite3.Connection,
    errors: Sequence[ImportErrorRecord],
) -> None:
    """Persist row-level CSV import errors."""
    conn.executemany(
        """
        INSERT INTO import_errors (
            error_id, file_id, original_filename, source_row_number,
            error_code, message, raw_row_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                err.error_id,
                err.file_id,
                err.original_filename,
                err.source_row_number,
                err.error_code,
                err.message,
                err.raw_row_json,
            )
            for err in errors
        ],
    )


def insert_events_idempotent(
    conn: sqlite3.Connection,
    events: Sequence[CanonicalFinancialEvent],
) -> tuple[int, list[CanonicalFinancialEvent]]:
    """Insert events while skipping idempotency_key duplicates.

    Returns (inserted_count, duplicate_events_skipped).
    """
    inserted = 0
    duplicates: list[CanonicalFinancialEvent] = []
    for evt in events:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO financial_events (
                event_id, idempotency_key, run_id, source_system, source_file_id,
                original_filename, source_row_number, event_type, external_reference,
                order_id, settlement_id, transaction_id, event_date, posted_date,
                amount, currency, description, status, raw_payload_json,
                reported_total_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                evt.event_id,
                evt.idempotency_key,
                evt.run_id,
                evt.source_system.value,
                evt.source_file_id,
                evt.original_filename,
                evt.source_row_number,
                evt.event_type.value,
                evt.external_reference,
                evt.order_id,
                evt.settlement_id,
                evt.transaction_id,
                evt.event_date.isoformat(),
                evt.posted_date.isoformat() if evt.posted_date else None,
                str(evt.amount),
                evt.currency,
                evt.description,
                evt.status.value,
                evt.raw_payload_json,
                str(evt.reported_total_amount) if evt.reported_total_amount is not None else None,
            ),
        )
        if cursor.rowcount == 1:
            inserted += 1
        else:
            duplicates.append(evt)
    return inserted, duplicates


def load_all_events(conn: sqlite3.Connection) -> list[CanonicalFinancialEvent]:
    """Load all persisted financial events ordered deterministically."""
    rows = conn.execute(
        """
        SELECT * FROM financial_events
        ORDER BY event_date, original_filename, source_row_number, event_id
        """
    ).fetchall()
    return [_row_to_event(row) for row in rows]


def _row_to_event(row: sqlite3.Row) -> CanonicalFinancialEvent:
    return CanonicalFinancialEvent(
        event_id=str(row["event_id"]),
        idempotency_key=str(row["idempotency_key"]),
        run_id=str(row["run_id"]),
        source_system=SourceSystem(str(row["source_system"])),
        source_file_id=str(row["source_file_id"]),
        original_filename=str(row["original_filename"]),
        source_row_number=int(row["source_row_number"]),
        event_type=EventType(str(row["event_type"])),
        external_reference=(
            str(row["external_reference"]) if row["external_reference"] is not None else None
        ),
        order_id=str(row["order_id"]) if row["order_id"] is not None else None,
        settlement_id=str(row["settlement_id"]) if row["settlement_id"] is not None else None,
        transaction_id=str(row["transaction_id"]) if row["transaction_id"] is not None else None,
        event_date=date.fromisoformat(str(row["event_date"])),
        posted_date=(date.fromisoformat(str(row["posted_date"])) if row["posted_date"] else None),
        amount=Decimal(str(row["amount"])),
        currency="INR",
        description=str(row["description"]),
        status=ReconciliationStatus(str(row["status"])),
        raw_payload_json=str(row["raw_payload_json"]),
        reported_total_amount=(
            Decimal(str(row["reported_total_amount"]))
            if row["reported_total_amount"] is not None
            else None
        ),
    )


def save_run_results(
    conn: sqlite3.Connection,
    summary: ReconciliationRunSummary,
    matches: Sequence[MatchRecord],
    cases: Sequence[InvestigationCase],
    started_at_iso: str,
) -> None:
    """Persist reconciliation run summary, matches, and investigation cases atomically."""
    now_iso = utc_now().isoformat()
    conn.execute(
        """
        INSERT INTO reconciliation_runs (
            run_id, period_id, rule_version, started_at, finished_at, summary_json
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            summary.run_id,
            summary.period_id,
            summary.rule_version,
            started_at_iso,
            now_iso,
            summary.model_dump_json(),
        ),
    )
    for match in matches:
        conn.execute(
            """
            INSERT INTO match_records (
                match_id, run_id, stage, confidence, method_name, expected_amount,
                matched_amount, amount_variance, date_variance_days, applied_rule,
                evidence_summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match.match_id,
                match.run_id,
                match.stage.value,
                match.confidence.value,
                match.method_name,
                str(match.expected_amount),
                str(match.matched_amount),
                str(match.amount_variance),
                match.date_variance_days,
                match.applied_rule,
                match.evidence_summary,
                match.created_at.isoformat(),
            ),
        )
        for member in match.members:
            conn.execute(
                """
                INSERT INTO match_members (match_id, event_id, role, allocated_amount)
                VALUES (?, ?, ?, ?)
                """,
                (match.match_id, member.event_id, member.role.value, str(member.allocated_amount)),
            )

    for case in cases:
        conn.execute(
            """
            INSERT INTO investigation_cases (
                case_id, run_id, classification, state, amount_at_issue, currency,
                event_date, age_days, priority_score, title, explanation,
                uncertainty_note, recommended_next_step, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case.case_id,
                case.run_id,
                case.classification.value,
                case.state.value,
                str(case.amount_at_issue),
                case.currency,
                case.event_date.isoformat(),
                case.age_days,
                str(case.priority_score),
                case.title,
                case.explanation,
                case.uncertainty_note,
                case.recommended_next_step,
                case.created_at.isoformat(),
                now_iso,
            ),
        )
        for link in case.evidence_links:
            conn.execute(
                """
                INSERT INTO case_evidence_links (
                    case_id, event_id, original_filename, source_row_number, evidence_role
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    case.case_id,
                    link.event_id,
                    link.original_filename,
                    link.source_row_number,
                    link.evidence_role.value,
                ),
            )
        for hyp in case.hypotheses:
            conn.execute(
                """
                INSERT INTO case_hypotheses (
                    hypothesis_id, case_id, classification, explanation,
                    evidence_strength, rule_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    hyp.hypothesis_id,
                    case.case_id,
                    hyp.classification.value,
                    hyp.explanation,
                    hyp.evidence_strength.value,
                    hyp.rule_id,
                ),
            )

    append_audit_log(
        conn,
        actor="system",
        action="reconciliation_run_completed",
        entity_type="reconciliation_run",
        entity_id=summary.run_id,
        after_payload={
            "matches_count": summary.matches_count,
            "exceptions_count": summary.exceptions_count,
            "unexplained_variance": str(summary.unexplained_variance),
            "invariants_passed": summary.invariants_passed,
        },
    )


def load_case(conn: sqlite3.Connection, case_id: str) -> InvestigationCase | None:
    """Load one investigation case with evidence links and hypotheses."""
    row = conn.execute(
        "SELECT * FROM investigation_cases WHERE case_id = ?", (case_id,)
    ).fetchone()
    if row is None:
        return None
    return _row_to_case(conn, row)


def list_cases(
    conn: sqlite3.Connection,
    run_id: str | None = None,
    state: CaseState | None = None,
) -> list[InvestigationCase]:
    """List investigation cases filtered optionally by run and state."""
    clauses: list[str] = []
    params: list[str] = []
    if run_id is not None:
        clauses.append("run_id = ?")
        params.append(run_id)
    if state is not None:
        clauses.append("state = ?")
        params.append(state.value)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM investigation_cases {where} ORDER BY case_id",
        params,
    ).fetchall()
    cases = [_row_to_case(conn, row) for row in rows]
    return sorted(cases, key=lambda c: (-c.priority_score, c.case_id))


def _row_to_case(conn: sqlite3.Connection, row: sqlite3.Row) -> InvestigationCase:
    case_id = str(row["case_id"])
    link_rows = conn.execute(
        "SELECT * FROM case_evidence_links WHERE case_id = ? ORDER BY source_row_number",
        (case_id,),
    ).fetchall()
    hyp_rows = conn.execute(
        "SELECT * FROM case_hypotheses WHERE case_id = ? ORDER BY hypothesis_id",
        (case_id,),
    ).fetchall()
    return InvestigationCase(
        case_id=case_id,
        run_id=str(row["run_id"]),
        classification=ExceptionClassification(str(row["classification"])),
        state=CaseState(str(row["state"])),
        amount_at_issue=Decimal(str(row["amount_at_issue"])),
        currency=str(row["currency"]),
        event_date=date.fromisoformat(str(row["event_date"])),
        age_days=int(row["age_days"]),
        priority_score=Decimal(str(row["priority_score"])),
        title=str(row["title"]),
        explanation=str(row["explanation"]),
        uncertainty_note=str(row["uncertainty_note"]),
        recommended_next_step=str(row["recommended_next_step"]),
        evidence_links=tuple(
            CaseEvidenceLink(
                event_id=str(lr["event_id"]),
                original_filename=str(lr["original_filename"]),
                source_row_number=int(lr["source_row_number"]),
                evidence_role=EvidenceRole(str(lr["evidence_role"])),
            )
            for lr in link_rows
        ),
        hypotheses=tuple(
            CaseHypothesis(
                hypothesis_id=str(hr["hypothesis_id"]),
                classification=ExceptionClassification(str(hr["classification"])),
                explanation=str(hr["explanation"]),
                evidence_strength=EvidenceStrength(str(hr["evidence_strength"])),
                rule_id=str(hr["rule_id"]),
            )
            for hr in hyp_rows
        ),
    )


def record_case_decision(conn: sqlite3.Connection, decision: CaseDecision) -> None:
    """Persist an auditable human decision and update case state."""
    conn.execute(
        """
        INSERT INTO case_decisions (
            decision_id, case_id, reviewer, previous_state, new_state,
            reason, evidence_note, decided_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            decision.decision_id,
            decision.case_id,
            decision.reviewer,
            decision.previous_state.value,
            decision.new_state.value,
            decision.reason,
            decision.evidence_note,
            decision.decided_at.isoformat(),
        ),
    )
    conn.execute(
        "UPDATE investigation_cases SET state = ?, updated_at = ? WHERE case_id = ?",
        (decision.new_state.value, decision.decided_at.isoformat(), decision.case_id),
    )
    append_audit_log(
        conn,
        actor=decision.reviewer,
        action="case_decision_recorded",
        entity_type="investigation_case",
        entity_id=decision.case_id,
        before_payload={"state": decision.previous_state.value},
        after_payload={
            "state": decision.new_state.value,
            "reason": decision.reason,
            "evidence_note": decision.evidence_note,
        },
    )


def append_audit_log(
    conn: sqlite3.Connection,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    before_payload: dict[str, object] | None = None,
    after_payload: dict[str, object] | None = None,
) -> None:
    """Append an immutable entry to the workspace audit log."""
    conn.execute(
        """
        INSERT INTO audit_log (
            audit_id, actor, action, entity_type, entity_id,
            before_json, after_json, occurred_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            _new_audit_id(),
            actor,
            action,
            entity_type,
            entity_id,
            json.dumps(before_payload) if before_payload is not None else None,
            json.dumps(after_payload) if after_payload is not None else None,
            utc_now().isoformat(),
        ),
    )


def load_latest_run_summary(conn: sqlite3.Connection) -> ReconciliationRunSummary | None:
    """Load the most recent ReconciliationRunSummary from the workspace."""
    row = conn.execute(
        "SELECT summary_json FROM reconciliation_runs ORDER BY finished_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    return ReconciliationRunSummary.model_validate_json(str(row["summary_json"]))

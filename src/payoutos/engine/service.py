"""End-to-end local reconciliation orchestration service."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from payoutos.engine.classifier import build_investigation_cases
from payoutos.engine.invariants import check_run_invariants, summarize_settlements
from payoutos.engine.matcher import run_staged_matching
from payoutos.ingestion.adapters.amazon_in_orders import parse_amazon_in_orders
from payoutos.ingestion.adapters.amazon_in_settlement import parse_amazon_in_settlement
from payoutos.ingestion.adapters.bank_csv import parse_bank_csv
from payoutos.ingestion.fingerprint import sha256_file
from payoutos.models import (
    CanonicalFinancialEvent,
    EventType,
    FileType,
    ImportErrorRecord,
    ImportStatus,
    InvestigationCase,
    MatchRecord,
    ReconciliationRunSummary,
    SettlementSummary,
    SourceFileRecord,
)
from payoutos.models.events import utc_now
from payoutos.storage.db import connect_workspace
from payoutos.storage.repositories import (
    ensure_period,
    find_file_by_hash,
    insert_events_idempotent,
    load_all_events,
    save_import_errors,
    save_run_results,
    save_source_file,
)

RULE_VERSION = "v0.1.0-deterministic"


@dataclass(frozen=True)
class ReconciliationBundle:
    """Complete output of a reconciliation execution."""

    summary: ReconciliationRunSummary
    settlements: list[SettlementSummary]
    matches: list[MatchRecord]
    relationship_links: list[MatchRecord]
    cases: list[InvestigationCase]
    import_errors: list[ImportErrorRecord]


def execute_reconciliation(
    workspace_path: Path,
    period_id: str,
    settlement_csv: Path,
    bank_csv: Path,
    orders_csv: Path | None = None,
    payout_lag_days: int = 5,
    as_of_date: date | None = None,
) -> ReconciliationBundle:
    """Run full idempotent ingestion, matching, classification, and persistence."""
    run_id = f"run_{uuid.uuid4().hex[:10]}"
    started_at_iso = utc_now().isoformat()
    conn = connect_workspace(workspace_path)
    try:
        ensure_period(conn, period_id=period_id, payout_lag_days=payout_lag_days)
        dup_files_skipped = 0
        dup_events: list[CanonicalFinancialEvent] = []
        all_import_errors: list[ImportErrorRecord] = []

        inputs: list[tuple[FileType, Path]] = [
            (FileType.AMAZON_IN_SETTLEMENT, settlement_csv),
            (FileType.BANK_STATEMENT, bank_csv),
        ]
        if orders_csv is not None:
            inputs.append((FileType.AMAZON_IN_ORDERS, orders_csv))

        for file_type, csv_path in inputs:
            file_hash = sha256_file(csv_path)
            existing = find_file_by_hash(conn, period_id, file_type, file_hash)
            if existing is not None:
                dup_files_skipped += 1
                continue

            file_id = f"file_{uuid.uuid4().hex[:10]}"
            if file_type == FileType.AMAZON_IN_SETTLEMENT:
                parsed = parse_amazon_in_settlement(csv_path, file_id=file_id, run_id=run_id)
            elif file_type == FileType.AMAZON_IN_ORDERS:
                parsed = parse_amazon_in_orders(csv_path, file_id=file_id, run_id=run_id)
            else:
                parsed = parse_bank_csv(csv_path, file_id=file_id, run_id=run_id)

            status = (
                ImportStatus.IMPORTED_WITH_WARNINGS
                if parsed.errors
                else ImportStatus.IMPORTED
            )
            # Save file metadata before inserting child events (FK constraint).
            save_source_file(
                conn,
                SourceFileRecord(
                    file_id=file_id,
                    period_id=period_id,
                    file_type=file_type,
                    adapter_version=parsed.adapter_version,
                    original_filename=csv_path.name,
                    sha256_hash=file_hash,
                    row_count=parsed.row_count,
                    valid_row_count=len(parsed.events),
                    invalid_row_count=len(parsed.errors),
                    duplicate_row_count=0,
                    status=status,
                ),
            )
            _, file_dups = insert_events_idempotent(conn, parsed.events)
            if file_dups:
                dup_events.extend(file_dups)
                conn.execute(
                    "UPDATE source_files SET duplicate_row_count = ?, status = ? WHERE file_id = ?",
                    (
                        len(file_dups),
                        ImportStatus.IMPORTED_WITH_WARNINGS.value,
                        file_id,
                    ),
                )
            if parsed.errors:
                all_import_errors.extend(parsed.errors)
                save_import_errors(conn, parsed.errors)

        events = load_all_events(conn)
        settlements = summarize_settlements(events, default_payout_lag_days=payout_lag_days)
        matching = run_staged_matching(
            events=events,
            settlements=settlements,
            run_id=run_id,
            payout_lag_days=payout_lag_days,
        )

        bank_events = [e for e in events if e.event_type == EventType.BANK_DEPOSIT]
        invariants_ok, invariant_warnings = check_run_invariants(
            settlements=settlements,
            matches=matching.matches,
            bank_events=bank_events,
        )

        effective_as_of = as_of_date or max(
            (e.event_date for e in events),
            default=date.today(),
        )
        cases = build_investigation_cases(
            events=events,
            settlements=settlements,
            matching=matching,
            duplicate_events=dup_events,
            run_id=run_id,
            as_of_date=effective_as_of,
            payout_lag_days=payout_lag_days,
        )

        total_expected = sum((s.expected_settlement for s in settlements), Decimal("0"))
        total_bank = sum((b.amount for b in bank_events), Decimal("0"))
        total_matched = sum((m.matched_amount for m in matching.matches), Decimal("0"))
        total_unmatched_set = sum(
            (s.expected_settlement for s in matching.unmatched_settlements), Decimal("0")
        )
        total_unmatched_bank = sum(
            (b.amount for b in matching.unmatched_bank_events), Decimal("0")
        )

        summary = ReconciliationRunSummary(
            run_id=run_id,
            period_id=period_id,
            rule_version=RULE_VERSION,
            imported_events_count=len(events),
            settlement_events_count=sum(
                1
                for e in events
                if e.source_system.value == "amazon_india" and e.event_type != EventType.ORDER_SALE
            ),
            order_events_count=sum(1 for e in events if e.event_type == EventType.ORDER_SALE),
            bank_events_count=len(bank_events),
            duplicate_files_skipped=dup_files_skipped,
            duplicate_rows_detected=len(dup_events),
            import_errors_count=len(all_import_errors),
            total_expected_settlement=total_expected,
            total_bank_deposits=total_bank,
            total_matched_amount=total_matched,
            total_unmatched_settlement_amount=total_unmatched_set,
            total_unmatched_bank_amount=total_unmatched_bank,
            unexplained_variance=total_expected - total_matched,
            matches_count=len(matching.matches),
            exceptions_count=len(cases),
            invariants_passed=invariants_ok,
            invariant_warnings=invariant_warnings,
        )

        save_run_results(
            conn=conn,
            summary=summary,
            matches=[*matching.matches, *matching.relationship_links],
            cases=cases,
            started_at_iso=started_at_iso,
        )
        conn.commit()
        return ReconciliationBundle(
            summary=summary,
            settlements=settlements,
            matches=matching.matches,
            relationship_links=matching.relationship_links,
            cases=cases,
            import_errors=all_import_errors,
        )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

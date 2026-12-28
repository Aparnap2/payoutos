"""Adversarial regression tests added during Stage D independent review."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from payoutos.engine.invariants import check_run_invariants, summarize_settlements
from payoutos.engine.matcher import run_staged_matching
from payoutos.ingestion.adapters.amazon_in_settlement import parse_amazon_in_settlement
from payoutos.models import CanonicalFinancialEvent, EventType, SourceSystem


def _evt(
    eid: str,
    etype: EventType,
    amt: str,
    d: str,
    sid: str | None = None,
    reported_total: str | None = None,
) -> CanonicalFinancialEvent:
    return CanonicalFinancialEvent(
        event_id=eid,
        idempotency_key=f"adv_{eid}",
        run_id="r_adv",
        source_system=(
            SourceSystem.BANK_CSV if etype == EventType.BANK_DEPOSIT else SourceSystem.AMAZON_INDIA
        ),
        source_file_id="f_adv",
        original_filename="adv.csv",
        source_row_number=2,
        event_type=etype,
        settlement_id=sid,
        event_date=date.fromisoformat(d),
        amount=Decimal(amt),
        description="adversarial test",
        raw_payload_json="{}",
        reported_total_amount=Decimal(reported_total) if reported_total else None,
    )


def test_combined_payout_refuses_match_when_competing_bank_deposit_exists() -> None:
    """Two identical INR 5000 deposits in the window must NOT greedily claim {3000, 2000}."""
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "3000.00", "2026-12-01", sid="SET-1"),
        _evt("s2", EventType.SETTLEMENT_CREDIT, "2000.00", "2026-12-01", sid="SET-2"),
        _evt("b1", EventType.BANK_DEPOSIT, "5000.00", "2026-12-03"),
        _evt("b2", EventType.BANK_DEPOSIT, "5000.00", "2026-12-04"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_adv01")
    assert len(res.matches) == 0
    assert {"b1", "b2"}.issubset(res.ambiguous_bank_ids)


def test_split_payout_refuses_match_when_competing_settlement_exists() -> None:
    """Two identical INR 5000 settlements in window must NOT greedily claim {2000, 3000}."""
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "5000.00", "2026-12-01", sid="SET-1"),
        _evt("s2", EventType.SETTLEMENT_CREDIT, "5000.00", "2026-12-02", sid="SET-2"),
        _evt("b1", EventType.BANK_DEPOSIT, "2000.00", "2026-12-04"),
        _evt("b2", EventType.BANK_DEPOSIT, "3000.00", "2026-12-04"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_adv02")
    assert len(res.matches) == 0
    assert {"SET-1", "SET-2"}.issubset(res.ambiguous_settlement_ids)


def test_conflicting_header_totals_trigger_invariant_warning() -> None:
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "1000.00", "2026-12-01",
             sid="SET-BAD", reported_total="1000.00"),
        _evt("s2", EventType.SETTLEMENT_CREDIT, "500.00", "2026-12-01",
             sid="SET-BAD", reported_total="1200.00"),
    ]
    sets = summarize_settlements(events)
    ok, warnings = check_run_invariants(sets, [], [])
    assert ok is False
    assert len(warnings) == 1
    assert "SET-BAD" in warnings[0]


def test_header_total_backfilled_when_summary_row_appears_last(tmp_path: Path) -> None:
    csv_path = tmp_path / "late_header.csv"
    csv_path.write_text(
        "settlement-id,posted-date,amount,currency,total-amount,amount-description\n"
        "SET-LATE,2026-12-01,1000.00,INR,,Principal\n"
        "SET-LATE,2026-12-02,,INR,1000.00,Summary total\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_settlement(csv_path, file_id="f1", run_id="r1")
    assert len(res.events) == 1
    assert res.events[0].reported_total_amount == Decimal("1000.00")


def test_negative_net_settlement_never_falsely_matched() -> None:
    events = [
        _evt("s1", EventType.REFUND_REVERSAL, "-1500.00", "2026-12-01", sid="SET-NEG"),
        _evt("b1", EventType.BANK_DEPOSIT, "1500.00", "2026-12-03"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_adv03")
    assert len(res.matches) == 0
    assert len(res.unmatched_settlements) == 1
    assert len(res.unmatched_bank_events) == 1


def test_blank_amount_without_header_total_is_flagged_as_error(tmp_path: Path) -> None:
    csv_path = tmp_path / "missing_amt.csv"
    csv_path.write_text(
        "settlement-id,posted-date,amount,currency,total-amount,amount-description\n"
        "SET-MISS,2026-12-01,,INR,,Corrupted line item\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_settlement(csv_path, file_id="f1", run_id="r1")
    assert len(res.events) == 0
    assert len(res.errors) == 1
    assert "Missing monetary amount" in res.errors[0].message


def test_conflicting_header_total_on_summary_row_is_captured(tmp_path: Path) -> None:
    csv_path = tmp_path / "conflict_summary.csv"
    csv_path.write_text(
        "settlement-id,posted-date,amount,currency,total-amount,amount-description\n"
        "SET-CONF,2026-12-01,1000.00,INR,1000.00,Principal\n"
        "SET-CONF,2026-12-02,,INR,1200.00,Conflicting summary total\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_settlement(csv_path, file_id="f1", run_id="r1")
    assert any(e.error_code == "CONFLICTING_HEADER_TOTAL" for e in res.errors)


def test_stage_2_refuses_bank_deposit_dated_before_settlement_start() -> None:
    stale_bank = CanonicalFinancialEvent(
        event_id="b_stale",
        idempotency_key="adv_b_stale",
        run_id="r_adv",
        source_system=SourceSystem.BANK_CSV,
        source_file_id="f_adv",
        original_filename="adv.csv",
        source_row_number=2,
        event_type=EventType.BANK_DEPOSIT,
        event_date=date(2025, 11, 1),
        amount=Decimal("4200.00"),
        description="OLD PAYOUT SET-1002",
        raw_payload_json="{}",
    )
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "4200.00", "2026-12-01", sid="SET-1002"),
        stale_bank,
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_adv04")
    assert len(res.matches) == 0
    assert "SET-1002" in res.ambiguous_settlement_ids
    assert "b_stale" in res.ambiguous_bank_ids


def test_csv_exception_register_neutralizes_formula_injection() -> None:
    from payoutos.reporting.renderer import _safe_csv_cell

    assert _safe_csv_cell("=HYPERLINK(\"http://evil\")").startswith("'=")
    assert _safe_csv_cell("+1+1").startswith("'+")
    assert _safe_csv_cell("@SUM(A1)").startswith("'@")
    assert _safe_csv_cell("Normal explanation") == "Normal explanation"

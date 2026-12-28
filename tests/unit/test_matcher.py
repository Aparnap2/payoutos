"""Unit tests for staged deterministic matching and ambiguity refusal."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from payoutos.engine.invariants import summarize_settlements
from payoutos.engine.matcher import run_staged_matching
from payoutos.models import (
    CanonicalFinancialEvent,
    EventType,
    MatchStage,
    SourceSystem,
)


def _evt(
    eid: str,
    etype: EventType,
    amt: str,
    d: str,
    sid: str | None = None,
    ref: str | None = None,
    desc: str = "test",
    oid: str | None = None,
) -> CanonicalFinancialEvent:
    return CanonicalFinancialEvent(
        event_id=eid,
        idempotency_key=f"idem_{eid}",
        run_id="r1",
        source_system=(
            SourceSystem.BANK_CSV
            if etype == EventType.BANK_DEPOSIT
            else SourceSystem.AMAZON_INDIA
        ),
        source_file_id="f1",
        original_filename="test.csv",
        source_row_number=2,
        event_type=etype,
        settlement_id=sid,
        external_reference=ref,
        order_id=oid,
        event_date=date.fromisoformat(d),
        amount=Decimal(amt),
        description=desc,
        raw_payload_json="{}",
    )


def test_stage_1_exact_ref_match() -> None:
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "1000.00", "2026-12-01", sid="SET-1", ref="UTR-1"),
        _evt("b1", EventType.BANK_DEPOSIT, "1000.00", "2026-12-02", ref="UTR-1"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_test01")
    assert len(res.matches) == 1
    assert res.matches[0].stage == MatchStage.EXACT_EXTERNAL_REF
    assert res.matches[0].matched_amount == Decimal("1000.00")


def test_conflicting_ref_totals_not_matched() -> None:
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "1000.00", "2026-12-01", sid="SET-1", ref="UTR-X"),
        _evt("b1", EventType.BANK_DEPOSIT, "950.00", "2026-12-02", ref="UTR-X"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_test02")
    assert len(res.matches) == 0
    assert "SET-1" in res.ambiguous_settlement_ids
    assert "b1" in res.ambiguous_bank_ids


def test_ambiguous_identical_amounts_same_day_never_auto_matched() -> None:
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "2500.00", "2026-12-01", sid="SET-A"),
        _evt("s2", EventType.SETTLEMENT_CREDIT, "2500.00", "2026-12-01", sid="SET-B"),
        _evt("b1", EventType.BANK_DEPOSIT, "2500.00", "2026-12-04"),
        _evt("b2", EventType.BANK_DEPOSIT, "2500.00", "2026-12-04"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_test03")
    assert len(res.matches) == 0
    assert len(res.unmatched_settlements) == 2
    assert len(res.unmatched_bank_events) == 2


def test_combined_and_split_payout_matching() -> None:
    events = [
        _evt("s1", EventType.SETTLEMENT_CREDIT, "3000.00", "2026-12-01", sid="SET-C1"),
        _evt("s2", EventType.SETTLEMENT_CREDIT, "2000.00", "2026-12-01", sid="SET-C2"),
        _evt("b_comb", EventType.BANK_DEPOSIT, "5000.00", "2026-12-03"),
        _evt("s3", EventType.SETTLEMENT_CREDIT, "7500.00", "2026-12-05", sid="SET-S1"),
        _evt("b_sp1", EventType.BANK_DEPOSIT, "4000.00", "2026-12-07"),
        _evt("b_sp2", EventType.BANK_DEPOSIT, "3500.00", "2026-12-07"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_test04")
    assert len(res.matches) == 2
    assert all(m.stage == MatchStage.SPLIT_OR_COMBINED_PAYOUT for m in res.matches)
    assert len(res.unmatched_settlements) == 0
    assert len(res.unmatched_bank_events) == 0


def test_stage_6_reserve_fifo_and_refund_link() -> None:
    events = [
        _evt("ord1", EventType.ORDER_SALE, "1200.00", "2026-11-25", oid="O-1"),
        _evt("ref1", EventType.REFUND_REVERSAL, "-1200.00", "2026-12-02", sid="SET-1", oid="O-1"),
        _evt("res_w", EventType.RESERVE_WITHHELD, "-1500.00", "2026-12-01", sid="SET-1"),
        _evt("res_r", EventType.RESERVE_RELEASE, "1500.00", "2026-12-10", sid="SET-2"),
    ]
    sets = summarize_settlements(events)
    res = run_staged_matching(events, sets, run_id="run_test05")
    methods = {r.method_name for r in res.relationship_links}
    assert "refund_to_order_link" in methods
    assert "reserve_release_to_withheld_fifo" in methods

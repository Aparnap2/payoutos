"""Deterministic 0-100 Marketplace Settlement Health Check scorer."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from payoutos.engine.invariants import summarize_settlements
from payoutos.engine.matcher import run_staged_matching
from payoutos.ingestion.adapters.base import ParseResult
from payoutos.models import HealthCheckDimension, HealthCheckReport


def compute_health_check(
    settlement_result: ParseResult,
    bank_result: ParseResult,
    orders_result: ParseResult | None = None,
    payout_lag_days: int = 5,
    files_analysed: Sequence[str] = (),
) -> HealthCheckReport:
    """Compute a read-only deterministic Data-Quality & Variance Snapshot."""
    all_events = [
        *settlement_result.events,
        *bank_result.events,
        *(orders_result.events if orders_result else []),
    ]

    # Detect duplicate idempotency keys within the provided files
    seen_keys: set[str] = set()
    dup_count = 0
    unique_events = []
    for evt in all_events:
        if evt.idempotency_key in seen_keys:
            dup_count += 1
        else:
            seen_keys.add(evt.idempotency_key)
            unique_events.append(evt)

    settlements = summarize_settlements(unique_events, default_payout_lag_days=payout_lag_days)
    matching = run_staged_matching(
        unique_events, settlements, run_id="healthcheck", payout_lag_days=payout_lag_days
    )

    warnings: list[str] = []
    total_errors = (
        len(settlement_result.errors)
        + len(bank_result.errors)
        + (len(orders_result.errors) if orders_result else 0)
    )
    if total_errors:
        warnings.append(f"{total_errors} malformed row(s) excluded from totals (see import log).")
    if dup_count:
        warnings.append(f"{dup_count} duplicate row(s) detected across input files.")

    # 1. Schema completeness (25 pts)
    req_total = (
        settlement_result.required_columns_total + bank_result.required_columns_total
    )
    req_matched = (
        settlement_result.required_columns_matched + bank_result.required_columns_matched
    )
    schema_score = round(25 * req_matched / req_total) if req_total else 0

    # 2. Row parse integrity (20 pts)
    total_rows = (
        settlement_result.row_count
        + bank_result.row_count
        + (orders_result.row_count if orders_result else 0)
    )
    valid_rows = total_rows - total_errors
    parse_score = round(20 * max(0, valid_rows) / total_rows) if total_rows else 0

    # 3. Period overlap (20 pts)
    period_start = min((s.start_date for s in settlements), default=None)
    period_end = max((s.end_date for s in settlements), default=None)
    bank_dates = [e.event_date for e in bank_result.events]
    bank_end = max(bank_dates) if bank_dates else None
    if period_end and bank_end:
        lag_covered = (bank_end - period_end).days
        if lag_covered >= payout_lag_days:
            overlap_score = 20
        elif lag_covered >= 0:
            overlap_score = round(20 * (lag_covered / payout_lag_days))
            warnings.append(
                f"Bank statement ends {lag_covered} day(s) after settlement cutoff "
                f"(recommended >= {payout_lag_days} days)."
            )
        else:
            overlap_score = 0
            warnings.append("Bank statement ends before the settlement period cutoff.")
    else:
        overlap_score = 0
        warnings.append("Insufficient dates to verify settlement-to-bank period overlap.")

    # 4. Duplicate hygiene (15 pts)
    dup_score = max(0, 15 - 5 * dup_count)

    # 5. Traceability (20 pts)
    variances = [
        s for s in settlements if s.reported_total_amount is not None and s.internal_variance != 0
    ]
    if not settlements:
        trace_score = 0
    elif not variances:
        trace_score = 20
    else:
        trace_score = max(0, 20 - round(20 * len(variances) / len(settlements)))
        warnings.append(f"{len(variances)} settlement batch(es) have header-vs-line variance.")

    total_score = schema_score + parse_score + overlap_score + dup_score + trace_score
    if total_score >= 85:
        band = "Ready for detailed variance investigation"
    elif total_score >= 60:
        band = "Usable, with minor data gaps noted"
    else:
        band = "Fix source export gaps before trusting variance totals"

    gross = sum((s.gross_credits for s in settlements), Decimal("0"))
    refunds = sum((s.refunds_reversals for s in settlements), Decimal("0"))
    fees_adj = sum(
        (
            s.marketplace_fees
            + s.fulfilment_shipping_fees
            + s.advertising_deductions
            + s.tax_deductions
            + s.adjustments
            + s.reimbursements
            + s.promotion_discounts
            + s.subscription_fees
            + s.unclassified
            for s in settlements
        ),
        Decimal("0"),
    )
    net_reserves = sum(
        (s.reserve_withheld + s.reserve_released for s in settlements), Decimal("0")
    )
    expected_net = sum((s.expected_settlement for s in settlements), Decimal("0"))
    matched_bank = sum((m.matched_amount for m in matching.matches), Decimal("0"))
    unexplained = expected_net - matched_bank

    next_steps: list[str] = []
    if dup_count:
        next_steps.append(f"Inspect {dup_count} duplicate row(s) in source CSVs.")
    if unexplained != Decimal("0"):
        next_steps.append(
            f"Run full reconciliation to investigate unexplained variance of INR {unexplained}."
        )
    if not next_steps:
        next_steps.append("No unexplained variance detected in this snapshot.")

    return HealthCheckReport(
        period_start=period_start,
        period_end=period_end,
        bank_end=bank_end,
        files_analysed=tuple(files_analysed),
        total_score=total_score,
        readiness_band=band,
        dimensions=(
            HealthCheckDimension(
                name="Schema completeness",
                score=schema_score,
                max_score=25,
                detail=f"{req_matched}/{req_total} required columns detected",
            ),
            HealthCheckDimension(
                name="Row parse integrity",
                score=parse_score,
                max_score=20,
                detail=f"{valid_rows}/{total_rows} rows parsed cleanly",
            ),
            HealthCheckDimension(
                name="Period overlap",
                score=overlap_score,
                max_score=20,
                detail=f"Bank ends {bank_end} vs settlement end {period_end}",
            ),
            HealthCheckDimension(
                name="Duplicate hygiene",
                score=dup_score,
                max_score=15,
                detail=f"{dup_count} duplicate row(s) detected",
            ),
            HealthCheckDimension(
                name="Traceability",
                score=trace_score,
                max_score=20,
                detail=f"{len(variances)} internal variance(s) across {len(settlements)} batch(es)",
            ),
        ),
        warnings=tuple(warnings),
        gross_settlement_credits=gross,
        refunds_and_reversals=refunds,
        fees_shipping_adjustments=fees_adj,
        net_reserve_movement=net_reserves,
        expected_net_payout=expected_net,
        matched_bank_deposits=matched_bank,
        unmatched_bank_deposits_count=len(matching.unmatched_bank_events),
        unexplained_variance=unexplained,
        duplicate_events_count=dup_count,
        recommended_next_steps=tuple(next_steps),
    )

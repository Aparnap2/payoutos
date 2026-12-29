"""Deterministic financial invariants using Decimal arithmetic only."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal

from payoutos.models import (
    CanonicalFinancialEvent,
    EventType,
    MatchMemberRole,
    MatchRecord,
    SettlementSummary,
)

SETTLEMENT_COMPONENT_TYPES: frozenset[EventType] = frozenset(
    {
        EventType.SETTLEMENT_CREDIT,
        EventType.REFUND_REVERSAL,
        EventType.MARKETPLACE_FEE,
        EventType.FULFILMENT_SHIPPING_FEE,
        EventType.ADVERTISING_DEDUCTION,
        EventType.TAX_DEDUCTION,
        EventType.ADJUSTMENT,
        EventType.REIMBURSEMENT,
        EventType.PROMOTION_DISCOUNT,
        EventType.SUBSCRIPTION_FEE,
        EventType.UNCLASSIFIED,
        EventType.RESERVE_WITHHELD,
        EventType.RESERVE_RELEASE,
    }
)


def summarize_settlements(
    events: Sequence[CanonicalFinancialEvent],
    default_payout_lag_days: int = 3,
) -> list[SettlementSummary]:
    """Compute per-settlement component sums and internal conservation checks."""
    grouped: dict[str, list[CanonicalFinancialEvent]] = defaultdict(list)
    for evt in events:
        if evt.event_type in SETTLEMENT_COMPONENT_TYPES and evt.settlement_id:
            grouped[evt.settlement_id].append(evt)

    summaries: list[SettlementSummary] = []
    for settlement_id in sorted(grouped):
        batch = grouped[settlement_id]
        dates = [e.event_date for e in batch]
        start_d = min(dates)
        end_d = max(dates)
        expected_deposit_date = end_d + timedelta(days=default_payout_lag_days)

        def _sum(target: EventType, items: list[CanonicalFinancialEvent] = batch) -> Decimal:
            return sum((e.amount for e in items if e.event_type == target), Decimal("0"))

        gross_credits = _sum(EventType.SETTLEMENT_CREDIT)
        refunds = _sum(EventType.REFUND_REVERSAL)
        mp_fees = _sum(EventType.MARKETPLACE_FEE)
        fulfilment = _sum(EventType.FULFILMENT_SHIPPING_FEE)
        ads = _sum(EventType.ADVERTISING_DEDUCTION)
        taxes = _sum(EventType.TAX_DEDUCTION)
        adjustments = _sum(EventType.ADJUSTMENT)
        reimbursements = _sum(EventType.REIMBURSEMENT)
        promotion_discounts = _sum(EventType.PROMOTION_DISCOUNT)
        subscription_fees = _sum(EventType.SUBSCRIPTION_FEE)
        unclassified = _sum(EventType.UNCLASSIFIED)
        reserve_withheld = _sum(EventType.RESERVE_WITHHELD)
        reserve_released = _sum(EventType.RESERVE_RELEASE)

        expected = (
            gross_credits
            + refunds
            + mp_fees
            + fulfilment
            + ads
            + taxes
            + adjustments
            + reimbursements
            + promotion_discounts
            + subscription_fees
            + unclassified
            + reserve_withheld
            + reserve_released
        )

        distinct_reported = sorted(
            {e.reported_total_amount for e in batch if e.reported_total_amount is not None}
        )
        reported_total = distinct_reported[0] if len(distinct_reported) == 1 else None
        if len(distinct_reported) > 1:
            # Surface conflicting header totals as an explicit non-zero internal variance.
            internal_variance = max(distinct_reported) - min(distinct_reported)
            reported_total = distinct_reported[0]
        else:
            internal_variance = (
                Decimal("0") if reported_total is None else expected - reported_total
            )

        ext_refs = [e.external_reference for e in batch if e.external_reference]
        ext_ref = ext_refs[0] if ext_refs else None

        summaries.append(
            SettlementSummary(
                settlement_id=settlement_id,
                start_date=start_d,
                end_date=end_d,
                expected_deposit_date=expected_deposit_date,
                gross_credits=gross_credits,
                refunds_reversals=refunds,
                marketplace_fees=mp_fees,
                fulfilment_shipping_fees=fulfilment,
                advertising_deductions=ads,
                tax_deductions=taxes,
                adjustments=adjustments,
                reimbursements=reimbursements,
                promotion_discounts=promotion_discounts,
                subscription_fees=subscription_fees,
                unclassified=unclassified,
                reserve_withheld=reserve_withheld,
                reserve_released=reserve_released,
                expected_settlement=expected,
                reported_total_amount=reported_total,
                internal_variance=internal_variance,
                external_reference=ext_ref,
            )
        )
    return summaries


def check_run_invariants(
    settlements: Sequence[SettlementSummary],
    matches: Sequence[MatchRecord],
    bank_events: Sequence[CanonicalFinancialEvent],
) -> tuple[bool, tuple[str, ...]]:
    """Verify core mathematical invariants across settlements, matches, and bank deposits."""
    warnings: list[str] = []

    for s in settlements:
        if s.reported_total_amount is not None and s.internal_variance != Decimal("0"):
            warnings.append(
                f"Settlement {s.settlement_id} internal variance {s.internal_variance} "
                f"(computed {s.expected_settlement} vs reported {s.reported_total_amount})"
            )

    # Check zero double-matching of bank deposits or settlement events.
    bank_by_id = {e.event_id: e for e in bank_events}
    allocated_by_bank: dict[str, Decimal] = defaultdict(Decimal)
    seen_bank_members: dict[str, int] = defaultdict(int)
    for m in matches:
        for member in m.members:
            if member.role == MatchMemberRole.BANK_ACTUAL:
                allocated_by_bank[member.event_id] += member.allocated_amount
                seen_bank_members[member.event_id] += 1

    for bank_id, alloc in allocated_by_bank.items():
        evt = bank_by_id.get(bank_id)
        if evt is None:
            warnings.append(f"Match references missing bank event {bank_id}")
            continue
        if alloc > abs(evt.amount):
            warnings.append(
                f"Bank event {bank_id} over-allocated: {alloc} > {abs(evt.amount)}"
            )
        if seen_bank_members[bank_id] > 1:
            warnings.append(
                f"Bank event {bank_id} appears in {seen_bank_members[bank_id]} matches"
            )

    return len(warnings) == 0, tuple(warnings)

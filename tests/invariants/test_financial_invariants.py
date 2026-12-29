"""Hypothesis property-based tests for financial conservation invariants."""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from payoutos.engine.invariants import summarize_settlements
from payoutos.models import CanonicalFinancialEvent, EventType, SourceSystem

COMPONENT_TYPES = [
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
]


@given(
    items=st.lists(
        st.tuples(
            st.sampled_from(COMPONENT_TYPES),
            st.decimals(
                min_value=Decimal("-50000.00"),
                max_value=Decimal("50000.00"),
                allow_nan=False,
                allow_infinity=False,
                places=2,
            ),
        ),
        min_size=1,
        max_size=25,
    )
)
def test_settlement_conservation_and_order_invariance(
    items: list[tuple[EventType, Decimal]],
) -> None:
    events = [
        CanonicalFinancialEvent(
            event_id=f"e_{i}",
            idempotency_key=f"k_{i}",
            run_id="r_prop",
            source_system=SourceSystem.AMAZON_INDIA,
            source_file_id="f_prop",
            original_filename="prop.csv",
            source_row_number=i + 2,
            event_type=etype,
            settlement_id="SET-PROP",
            event_date=date(2026, 12, 1),
            amount=amt,
            description="prop",
            raw_payload_json="{}",
        )
        for i, (etype, amt) in enumerate(items)
    ]
    expected_sum = sum((amt for _, amt in items), Decimal("0"))
    summary_a = summarize_settlements(events)[0]

    shuffled = list(events)
    random.Random(42).shuffle(shuffled)
    summary_b = summarize_settlements(shuffled)[0]

    assert summary_a.expected_settlement == expected_sum
    assert summary_b.expected_settlement == expected_sum

"""Exception classifier and InvestigationCase builder."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from payoutos.engine.matcher import MatchingResult
from payoutos.models import (
    CanonicalFinancialEvent,
    CaseEvidenceLink,
    CaseHypothesis,
    CaseState,
    EventType,
    EvidenceRole,
    EvidenceStrength,
    ExceptionClassification,
    InvestigationCase,
    SettlementSummary,
)

# Conservative default rule threshold (illustrative rule v0.1).
# Override when seller-specific fee schedules are confirmed by a domain expert.
DEFAULT_MAX_REFERRAL_FEE_PCT = Decimal("0.20")


def compute_priority_score(
    amount_at_issue: Decimal,
    evidence_strength: EvidenceStrength,
    age_days: int,
) -> Decimal:
    """Deterministic ranking aid (never a recovery probability)."""
    strength_weight = {
        EvidenceStrength.HIGH: Decimal("1.0"),
        EvidenceStrength.MEDIUM: Decimal("0.7"),
        EvidenceStrength.LOW: Decimal("0.4"),
    }[evidence_strength]
    if age_days >= 30:
        time_weight = Decimal("1.5")
    elif age_days >= 15:
        time_weight = Decimal("1.2")
    else:
        time_weight = Decimal("1.0")
    return (abs(amount_at_issue) * strength_weight * time_weight).quantize(Decimal("0.01"))


def build_investigation_cases(
    events: Sequence[CanonicalFinancialEvent],
    settlements: Sequence[SettlementSummary],
    matching: MatchingResult,
    duplicate_events: Sequence[CanonicalFinancialEvent],
    run_id: str,
    as_of_date: date,
    payout_lag_days: int = 5,
    max_referral_fee_pct: Decimal = DEFAULT_MAX_REFERRAL_FEE_PCT,
) -> list[InvestigationCase]:
    """Convert unmatched records, duplicates, reserves, and fee variances into cases."""
    cases: list[InvestigationCase] = []
    seq = 0

    def _next_case_id() -> str:
        nonlocal seq
        seq += 1
        return f"CASE-{run_id[-6:]}-{seq:03d}"

    events_by_settlement: dict[str, list[CanonicalFinancialEvent]] = defaultdict(list)
    for evt in events:
        if evt.settlement_id:
            events_by_settlement[evt.settlement_id].append(evt)

    # 1. Internal settlement header variance
    for s in settlements:
        if s.reported_total_amount is not None and s.internal_variance != Decimal("0"):
            links = tuple(
                CaseEvidenceLink(
                    event_id=e.event_id,
                    original_filename=e.original_filename,
                    source_row_number=e.source_row_number,
                    evidence_role=EvidenceRole.PRIMARY,
                )
                for e in events_by_settlement.get(s.settlement_id, [])
            )
            age = max(0, (as_of_date - s.end_date).days)
            cases.append(
                InvestigationCase(
                    case_id=_next_case_id(),
                    run_id=run_id,
                    classification=ExceptionClassification.SETTLEMENT_INTERNAL_VARIANCE,
                    state=CaseState.HUMAN_REVIEW,
                    amount_at_issue=abs(s.internal_variance),
                    event_date=s.end_date,
                    age_days=age,
                    priority_score=compute_priority_score(
                        s.internal_variance, EvidenceStrength.HIGH, age
                    ),
                    title=f"Settlement {s.settlement_id} component sum differs from header total",
                    explanation=(
                        f"Computed component sum INR {s.expected_settlement} differs from "
                        f"reported total INR {s.reported_total_amount}."
                    ),
                    uncertainty_note=(
                        "Source export may omit a summary line item, have conflicting header "
                        "totals, or include an unparsed row."
                    ),
                    recommended_next_step=(
                        "Verify import errors and compare against the full settlement report."
                    ),
                    evidence_links=links,
                    hypotheses=(
                        CaseHypothesis(
                            hypothesis_id=f"hyp_{run_id[-6:]}_{seq:03d}_1",
                            classification=ExceptionClassification.SETTLEMENT_INTERNAL_VARIANCE,
                            explanation="Missing or malformed line item in settlement export.",
                            evidence_strength=EvidenceStrength.HIGH,
                            rule_id="inv_settlement_header_check_v0.1",
                        ),
                    ),
                )
            )

    # 2. Unmatched settlements (timing difference vs ambiguous vs unclassified)
    for s in matching.unmatched_settlements:
        age = max(0, (as_of_date - s.end_date).days)
        is_ambig = s.settlement_id in matching.ambiguous_settlement_ids
        if is_ambig:
            classification = ExceptionClassification.BANK_MISMATCH
            title = f"Ambiguous bank match for settlement {s.settlement_id}"
            explanation = (
                f"Multiple candidate bank deposits or conflicting references prevented "
                f"automatic matching for INR {s.expected_settlement}."
            )
            uncertainty = "Automatic matching was refused to prevent a false reconciliation."
            next_step = "Match manually using bank UTR/narration and settlement payout date."
            strength = EvidenceStrength.MEDIUM
        elif age <= payout_lag_days:
            classification = ExceptionClassification.TIMING_DIFFERENCE
            title = f"Settlement {s.settlement_id} awaiting bank deposit (within window)"
            explanation = (
                f"Settlement ended {s.end_date.isoformat()} ({age} day(s) ago), within the "
                f"{payout_lag_days}-day payout lag window."
            )
            uncertainty = "Bank deposit may appear in the next statement export."
            next_step = "Monitor next bank statement cycle before escalating."
            strength = EvidenceStrength.HIGH
        else:
            classification = ExceptionClassification.UNCLASSIFIED
            title = f"Unmatched settlement {s.settlement_id} past payout window"
            explanation = (
                f"Expected payout INR {s.expected_settlement} has no unique bank deposit "
                f"match after {age} day(s)."
            )
            uncertainty = "Do not assume missing cash; deposit may be bundled outside this export."
            next_step = "Check subsequent bank statements and Amazon payout transfer reference."
            strength = EvidenceStrength.MEDIUM

        links = tuple(
            CaseEvidenceLink(
                event_id=e.event_id,
                original_filename=e.original_filename,
                source_row_number=e.source_row_number,
                evidence_role=EvidenceRole.PRIMARY,
            )
            for e in events_by_settlement.get(s.settlement_id, [])
        )
        cases.append(
            InvestigationCase(
                case_id=_next_case_id(),
                run_id=run_id,
                classification=classification,
                state=CaseState.HUMAN_REVIEW,
                amount_at_issue=abs(s.expected_settlement),
                event_date=s.end_date,
                age_days=age,
                priority_score=compute_priority_score(s.expected_settlement, strength, age),
                title=title,
                explanation=explanation,
                uncertainty_note=uncertainty,
                recommended_next_step=next_step,
                evidence_links=links,
                hypotheses=(
                    CaseHypothesis(
                        hypothesis_id=f"hyp_{run_id[-6:]}_{seq:03d}_1",
                        classification=classification,
                        explanation=explanation,
                        evidence_strength=strength,
                        rule_id="unmatched_settlement_rule_v0.1",
                    ),
                ),
            )
        )

    # 3. Unmatched bank deposits
    for b in matching.unmatched_bank_events:
        age = max(0, (as_of_date - b.event_date).days)
        is_ambig = b.event_id in matching.ambiguous_bank_ids
        cases.append(
            InvestigationCase(
                case_id=_next_case_id(),
                run_id=run_id,
                classification=ExceptionClassification.BANK_MISMATCH,
                state=CaseState.HUMAN_REVIEW,
                amount_at_issue=abs(b.amount),
                event_date=b.event_date,
                age_days=age,
                priority_score=compute_priority_score(b.amount, EvidenceStrength.MEDIUM, age),
                title=f"Unmatched bank deposit on {b.event_date.isoformat()}",
                explanation=(
                    f"Bank deposit INR {b.amount} ({b.description}) could not be uniquely "
                    f"attributed to a settlement batch"
                    + (" due to ambiguity." if is_ambig else ".")
                ),
                uncertainty_note=(
                    "May belong to an earlier/later settlement cycle or non-marketplace deposit."
                ),
                recommended_next_step="Verify remittance advice or UTR against Seller Central.",
                evidence_links=(
                    CaseEvidenceLink(
                        event_id=b.event_id,
                        original_filename=b.original_filename,
                        source_row_number=b.source_row_number,
                        evidence_role=EvidenceRole.PRIMARY,
                    ),
                ),
            )
        )

    # 4. Duplicate events flagged during idempotent ingestion
    for dup in duplicate_events:
        age = max(0, (as_of_date - dup.event_date).days)
        cases.append(
            InvestigationCase(
                case_id=_next_case_id(),
                run_id=run_id,
                classification=ExceptionClassification.DUPLICATE_EVENT,
                state=CaseState.HUMAN_REVIEW,
                amount_at_issue=abs(dup.amount),
                event_date=dup.event_date,
                age_days=age,
                priority_score=compute_priority_score(dup.amount, EvidenceStrength.HIGH, age),
                title=f"Duplicate row skipped: {dup.original_filename} row {dup.source_row_number}",
                explanation=(
                    f"Row {dup.source_row_number} matched an existing idempotency key "
                    f"for INR {dup.amount} and was NOT double-counted."
                ),
                uncertainty_note=(
                    "Confirm whether source system exported a duplicate or two legitimate "
                    "identical transactions without distinct IDs."
                ),
                recommended_next_step="Verify transaction ID uniqueness in the source CSV.",
                evidence_links=(
                    CaseEvidenceLink(
                        event_id=dup.event_id,
                        original_filename=dup.original_filename,
                        source_row_number=dup.source_row_number,
                        evidence_role=EvidenceRole.PRIMARY,
                    ),
                ),
            )
        )

    # 5. Possible fee discrepancies (conservative rule check — never asserts money owed)
    credits_by_order: dict[str, Decimal] = defaultdict(Decimal)
    fees_by_order: dict[str, list[CanonicalFinancialEvent]] = defaultdict(list)
    for evt in events:
        if not evt.order_id:
            continue
        if evt.event_type == EventType.SETTLEMENT_CREDIT:
            credits_by_order[evt.order_id] += evt.amount
        elif evt.event_type == EventType.MARKETPLACE_FEE:
            fees_by_order[evt.order_id].append(evt)

    for order_id in sorted(fees_by_order):
        gross = credits_by_order.get(order_id, Decimal("0"))
        if gross <= Decimal("0"):
            continue
        fee_evts = fees_by_order[order_id]
        actual_fee = abs(sum((f.amount for f in fee_evts), Decimal("0")))
        expected_cap = (gross * max_referral_fee_pct).quantize(Decimal("0.01"))
        if actual_fee > expected_cap:
            variance = actual_fee - expected_cap
            ref_date = max(f.event_date for f in fee_evts)
            age = max(0, (as_of_date - ref_date).days)
            links = tuple(
                CaseEvidenceLink(
                    event_id=f.event_id,
                    original_filename=f.original_filename,
                    source_row_number=f.source_row_number,
                    evidence_role=EvidenceRole.PRIMARY,
                )
                for f in fee_evts
            )
            cases.append(
                InvestigationCase(
                    case_id=_next_case_id(),
                    run_id=run_id,
                    classification=ExceptionClassification.FEE_DISCREPANCY,
                    state=CaseState.HUMAN_REVIEW,
                    amount_at_issue=variance,
                    event_date=ref_date,
                    age_days=age,
                    priority_score=compute_priority_score(variance, EvidenceStrength.MEDIUM, age),
                    title=f"Possible fee variance on order {order_id}",
                    explanation=(
                        f"Marketplace fee INR {actual_fee} exceeds the configured rule cap "
                        f"({max_referral_fee_pct * 100}% of INR {gross} = INR {expected_cap}) "
                        f"by INR {variance}."
                    ),
                    uncertainty_note=(
                        "Unverified variance — actual category fee rate or fixed closing fee "
                        "may legitimately exceed the generic rule cap."
                    ),
                    recommended_next_step=(
                        "Verify applicable Amazon India fee schedule for this SKU/category "
                        "before considering any dispute."
                    ),
                    evidence_links=links,
                    hypotheses=(
                        CaseHypothesis(
                            hypothesis_id=f"hyp_{run_id[-6:]}_{seq:03d}_1",
                            classification=ExceptionClassification.FEE_DISCREPANCY,
                            explanation=(
                                "Fee exceeded configured rule cap; may be category rate "
                                "mismatch or deduction requiring verification."
                            ),
                            evidence_strength=EvidenceStrength.MEDIUM,
                            rule_id="fee_cap_rule_v0.1",
                        ),
                    ),
                )
            )

    # 6. Track reserve movements explicitly for visibility
    for evt in events:
        if evt.event_type == EventType.RESERVE_WITHHELD:
            age = max(0, (as_of_date - evt.event_date).days)
            cases.append(
                InvestigationCase(
                    case_id=_next_case_id(),
                    run_id=run_id,
                    classification=ExceptionClassification.RESERVE_WITHHELD,
                    state=CaseState.HUMAN_REVIEW,
                    amount_at_issue=abs(evt.amount),
                    event_date=evt.event_date,
                    age_days=age,
                    priority_score=compute_priority_score(evt.amount, EvidenceStrength.HIGH, age),
                    title=f"Reserve withheld in settlement {evt.settlement_id or 'N/A'}",
                    explanation=(
                        f"INR {abs(evt.amount)} withheld as reserve on "
                        f"{evt.event_date.isoformat()}. Track for release in a future cycle."
                    ),
                    uncertainty_note="Reserve withholding is usually temporary, not lost cash.",
                    recommended_next_step=(
                        "Monitor future settlements for matching reserve release."
                    ),
                    evidence_links=(
                        CaseEvidenceLink(
                            event_id=evt.event_id,
                            original_filename=evt.original_filename,
                            source_row_number=evt.source_row_number,
                            evidence_role=EvidenceRole.PRIMARY,
                        ),
                    ),
                )
            )

    # 7. Cross-period refunds lacking an imported order record (missing_event indicator)
    known_order_ids = {
        e.order_id for e in events if e.event_type == EventType.ORDER_SALE and e.order_id
    }
    for evt in events:
        if (
            evt.event_type == EventType.REFUND_REVERSAL
            and evt.order_id
            and known_order_ids
            and evt.order_id not in known_order_ids
        ):
            age = max(0, (as_of_date - evt.event_date).days)
            cases.append(
                InvestigationCase(
                    case_id=_next_case_id(),
                    run_id=run_id,
                    classification=ExceptionClassification.REFUND_ADJUSTMENT,
                    state=CaseState.HUMAN_REVIEW,
                    amount_at_issue=abs(evt.amount),
                    event_date=evt.event_date,
                    age_days=age,
                    priority_score=compute_priority_score(
                        evt.amount, EvidenceStrength.MEDIUM, age
                    ),
                    title=f"Cross-period refund for order {evt.order_id}",
                    explanation=(
                        f"Refund INR {abs(evt.amount)} references order {evt.order_id}, "
                        f"which is not present in the imported orders period."
                    ),
                    uncertainty_note=(
                        "Likely belongs to an order sold in a prior reporting period."
                    ),
                    recommended_next_step=(
                        "Import earlier orders export to verify the original sale date."
                    ),
                    evidence_links=(
                        CaseEvidenceLink(
                            event_id=evt.event_id,
                            original_filename=evt.original_filename,
                            source_row_number=evt.source_row_number,
                            evidence_role=EvidenceRole.PRIMARY,
                        ),
                    ),
                )
            )

    # 8. Unclassified or conflicting-rule settlement rows (zero silent guesses)
    for evt in events:
        if evt.event_type == EventType.UNCLASSIFIED:
            age = max(0, (as_of_date - evt.event_date).days)
            cases.append(
                InvestigationCase(
                    case_id=_next_case_id(),
                    run_id=run_id,
                    classification=ExceptionClassification.UNCLASSIFIED,
                    state=CaseState.HUMAN_REVIEW,
                    amount_at_issue=abs(evt.amount),
                    event_date=evt.event_date,
                    age_days=age,
                    priority_score=compute_priority_score(
                        evt.amount, EvidenceStrength.MEDIUM, age
                    ),
                    title=f"Unclassified settlement row: {evt.description}",
                    explanation=(
                        f"Row {evt.source_row_number} ({evt.original_filename}) for INR "
                        f"{evt.amount} matched no single unambiguous rule and was NOT silently "
                        f"guessed as an adjustment or credit."
                    ),
                    uncertainty_note=(
                        "Included in settlement totals for conservation; category requires "
                        "human confirmation against the source report."
                    ),
                    recommended_next_step=(
                        "Review transaction-type, amount-type, and amount-description in the "
                        "source export and confirm the proper event category."
                    ),
                    evidence_links=(
                        CaseEvidenceLink(
                            event_id=evt.event_id,
                            original_filename=evt.original_filename,
                            source_row_number=evt.source_row_number,
                            evidence_role=EvidenceRole.PRIMARY,
                        ),
                    ),
                )
            )

    return sorted(cases, key=lambda c: (-c.priority_score, c.case_id))

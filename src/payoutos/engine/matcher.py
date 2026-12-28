"""Staged deterministic matching engine with strict ambiguity refusal."""

from __future__ import annotations

import itertools
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from payoutos.models import (
    CanonicalFinancialEvent,
    EventType,
    MatchConfidence,
    MatchMember,
    MatchMemberRole,
    MatchRecord,
    MatchStage,
    SettlementSummary,
)

MAX_COMBINED_SUBSET = 6
MAX_SPLIT_SUBSET = 4


@dataclass(frozen=True)
class MatchingResult:
    """Outputs of the staged deterministic reconciliation matcher."""

    matches: list[MatchRecord]
    relationship_links: list[MatchRecord]
    unmatched_settlements: list[SettlementSummary]
    unmatched_bank_events: list[CanonicalFinancialEvent]
    ambiguous_settlement_ids: frozenset[str]
    ambiguous_bank_ids: frozenset[str]


def _settlement_events_map(
    events: Sequence[CanonicalFinancialEvent],
) -> dict[str, list[CanonicalFinancialEvent]]:
    grouped: dict[str, list[CanonicalFinancialEvent]] = defaultdict(list)
    for evt in events:
        if evt.settlement_id and evt.event_type != EventType.ORDER_SALE:
            grouped[evt.settlement_id].append(evt)
    return grouped


def _whole_token_in_text(token: str, text: str) -> bool:
    if not token:
        return False
    pattern = rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _build_settlement_members(
    settlement_events: Sequence[CanonicalFinancialEvent],
) -> tuple[MatchMember, ...]:
    return tuple(
        MatchMember(
            event_id=evt.event_id,
            role=MatchMemberRole.SOURCE_EXPECTED,
            allocated_amount=evt.amount,
        )
        for evt in settlement_events
    )


def run_staged_matching(
    events: Sequence[CanonicalFinancialEvent],
    settlements: Sequence[SettlementSummary],
    run_id: str,
    payout_lag_days: int = 5,
) -> MatchingResult:
    """Match settlement batches to bank deposits deterministically across Stages 1-6.

    Never forces ambiguous candidates into a match.
    """
    set_events_by_id = _settlement_events_map(events)
    unmatched_sets: dict[str, SettlementSummary] = {s.settlement_id: s for s in settlements}
    bank_deposits = [e for e in events if e.event_type == EventType.BANK_DEPOSIT]
    unmatched_banks: dict[str, CanonicalFinancialEvent] = {e.event_id: e for e in bank_deposits}

    matches: list[MatchRecord] = []
    ambiguous_sets: set[str] = set()
    ambiguous_banks: set[str] = set()
    match_seq = 0

    def _next_match_id() -> str:
        nonlocal match_seq
        match_seq += 1
        return f"m_{run_id[-6:]}_{match_seq:04d}"

    def _record_match(
        stage: MatchStage,
        confidence: MatchConfidence,
        method_name: str,
        chosen_sets: list[SettlementSummary],
        chosen_banks: list[CanonicalFinancialEvent],
        applied_rule: str,
        evidence_summary: str,
    ) -> None:
        exp_amt = sum((s.expected_settlement for s in chosen_sets), Decimal("0"))
        bank_amt = sum((b.amount for b in chosen_banks), Decimal("0"))
        max_set_date = max(s.end_date for s in chosen_sets)
        max_bank_date = max(b.event_date for b in chosen_banks)
        date_var = (max_bank_date - max_set_date).days
        members: list[MatchMember] = []
        for s in chosen_sets:
            members.extend(_build_settlement_members(set_events_by_id.get(s.settlement_id, [])))
        for b in chosen_banks:
            members.append(
                MatchMember(
                    event_id=b.event_id,
                    role=MatchMemberRole.BANK_ACTUAL,
                    allocated_amount=b.amount,
                )
            )
        matches.append(
            MatchRecord(
                match_id=_next_match_id(),
                run_id=run_id,
                stage=stage,
                confidence=confidence,
                method_name=method_name,
                expected_amount=exp_amt,
                matched_amount=bank_amt,
                amount_variance=exp_amt - bank_amt,
                date_variance_days=date_var,
                applied_rule=applied_rule,
                evidence_summary=evidence_summary,
                members=tuple(members),
            )
        )
        for s in chosen_sets:
            unmatched_sets.pop(s.settlement_id, None)
        for b in chosen_banks:
            unmatched_banks.pop(b.event_id, None)

    # Stage 1: Exact external reference (UTR / payout ref) + exact amount equality
    sets_by_ref: dict[str, list[SettlementSummary]] = defaultdict(list)
    for s in unmatched_sets.values():
        if s.external_reference:
            sets_by_ref[s.external_reference.strip().upper()].append(s)

    banks_by_ref: dict[str, list[CanonicalFinancialEvent]] = defaultdict(list)
    for b in unmatched_banks.values():
        if b.external_reference:
            banks_by_ref[b.external_reference.strip().upper()].append(b)

    for ref in sorted(sets_by_ref.keys() & banks_by_ref.keys()):
        s_group = sets_by_ref[ref]
        b_group = banks_by_ref[ref]
        s_sum = sum((s.expected_settlement for s in s_group), Decimal("0"))
        b_sum = sum((b.amount for b in b_group), Decimal("0"))
        if s_sum == b_sum and s_sum > Decimal("0"):
            _record_match(
                stage=MatchStage.EXACT_EXTERNAL_REF,
                confidence=MatchConfidence.EXACT,
                method_name="exact_external_ref",
                chosen_sets=s_group,
                chosen_banks=b_group,
                applied_rule="ref_equal_and_sum_equal",
                evidence_summary=(
                    f"Matched external reference {ref} for INR {s_sum} "
                    f"({len(s_group)} settlement(s) <-> {len(b_group)} bank deposit(s))"
                ),
            )
        else:
            for s in s_group:
                ambiguous_sets.add(s.settlement_id)
            for b in b_group:
                ambiguous_banks.add(b.event_id)

    # Stage 2: Unique settlement_id appearing verbatim in bank narration + exact amount
    for s in list(unmatched_sets.values()):
        if s.expected_settlement <= Decimal("0"):
            continue
        candidates = [
            b
            for b in unmatched_banks.values()
            if _whole_token_in_text(s.settlement_id, b.description)
            and b.amount == s.expected_settlement
        ]
        valid_date_candidates = [b for b in candidates if b.event_date >= s.start_date]
        if len(candidates) == 1 and len(valid_date_candidates) == 1:
            _record_match(
                stage=MatchStage.EXACT_TRANSACTION_ID,
                confidence=MatchConfidence.EXACT,
                method_name="exact_settlement_id_in_narration",
                chosen_sets=[s],
                chosen_banks=valid_date_candidates,
                applied_rule="settlement_id_token_and_amount_equal",
                evidence_summary=(
                    f"Settlement ID {s.settlement_id} found in bank narration "
                    f"(row {valid_date_candidates[0].source_row_number}) "
                    f"for INR {s.expected_settlement}"
                ),
            )
        elif candidates:
            ambiguous_sets.add(s.settlement_id)
            ambiguous_banks.update(c.event_id for c in candidates)

    # Stage 3: Exact amount and exact expected deposit date (strictly unique 1:1)
    s_by_amt_date: dict[tuple[Decimal, str], list[SettlementSummary]] = defaultdict(list)
    b_by_amt_date: dict[tuple[Decimal, str], list[CanonicalFinancialEvent]] = defaultdict(list)
    for s in unmatched_sets.values():
        if s.expected_settlement > Decimal("0"):
            s_by_amt_date[(s.expected_settlement, s.expected_deposit_date.isoformat())].append(s)
    for b in unmatched_banks.values():
        b_by_amt_date[(b.amount, b.event_date.isoformat())].append(b)

    for key in sorted(s_by_amt_date.keys() & b_by_amt_date.keys()):
        sg = s_by_amt_date[key]
        bg = b_by_amt_date[key]
        if len(sg) == 1 and len(bg) == 1:
            _record_match(
                stage=MatchStage.EXACT_AMOUNT_AND_DATE,
                confidence=MatchConfidence.HIGH,
                method_name="exact_amount_and_date",
                chosen_sets=sg,
                chosen_banks=bg,
                applied_rule="unique_amount_and_expected_date",
                evidence_summary=(
                    f"Unique 1:1 match on INR {key[0]} and date {key[1]}"
                ),
            )
        else:
            ambiguous_sets.update(s.settlement_id for s in sg)
            ambiguous_banks.update(b.event_id for b in bg)

    # Stage 4: Exact amount within configurable payout lag window (strictly unique 1:1)
    window_matches: list[tuple[SettlementSummary, list[CanonicalFinancialEvent]]] = []
    for s in sorted(unmatched_sets.values(), key=lambda x: x.settlement_id):
        if s.expected_settlement <= Decimal("0"):
            continue
        candidates = [
            b
            for b in unmatched_banks.values()
            if b.amount == s.expected_settlement
            and 0 <= (b.event_date - s.end_date).days <= payout_lag_days
        ]
        if len(candidates) == 1:
            window_matches.append((s, candidates))
        elif len(candidates) > 1:
            ambiguous_sets.add(s.settlement_id)
            ambiguous_banks.update(c.event_id for c in candidates)

    # Guard against two settlements claiming the same single bank deposit.
    claims_per_bank: dict[str, list[SettlementSummary]] = defaultdict(list)
    for s, cands in window_matches:
        claims_per_bank[cands[0].event_id].append(s)

    for s, cands in window_matches:
        bank_evt = cands[0]
        if len(claims_per_bank[bank_evt.event_id]) == 1 and bank_evt.event_id in unmatched_banks:
            _record_match(
                stage=MatchStage.AMOUNT_WITH_DATE_WINDOW,
                confidence=MatchConfidence.HIGH,
                method_name="amount_with_date_window",
                chosen_sets=[s],
                chosen_banks=[bank_evt],
                applied_rule=f"unique_amount_within_{payout_lag_days}d_window",
                evidence_summary=(
                    f"Unique 1:1 match for INR {s.expected_settlement} within "
                    f"{(bank_evt.event_date - s.end_date).days} day(s)"
                ),
            )
        else:
            ambiguous_sets.add(s.settlement_id)
            ambiguous_banks.add(bank_evt.event_id)

    # Stage 5a: Combined payout (N:1 — 2..MAX_COMBINED_SUBSET settlements == 1 bank deposit)
    for b in sorted(list(unmatched_banks.values()), key=lambda x: (x.event_date, x.event_id)):
        if b.event_id not in unmatched_banks or b.amount <= Decimal("0"):
            continue
        # Guard against another unmatched bank deposit with the exact same amount in window.
        competing_banks = [
            other
            for other in unmatched_banks.values()
            if other.event_id != b.event_id
            and other.amount == b.amount
            and abs((other.event_date - b.event_date).days) <= payout_lag_days + 3
        ]
        if competing_banks:
            ambiguous_banks.add(b.event_id)
            ambiguous_banks.update(other.event_id for other in competing_banks)
            continue
        eligible_sets = [
            s
            for s in unmatched_sets.values()
            if s.expected_settlement > Decimal("0")
            and 0 <= (b.event_date - s.end_date).days <= payout_lag_days + 3
        ]
        if len(eligible_sets) < 2:
            continue
        solutions: list[tuple[SettlementSummary, ...]] = []
        upper_r = min(len(eligible_sets), MAX_COMBINED_SUBSET)
        for r in range(2, upper_r + 1):
            for combo in itertools.combinations(eligible_sets, r):
                if sum((s.expected_settlement for s in combo), Decimal("0")) == b.amount:
                    solutions.append(combo)
                    if len(solutions) > 1:
                        break
            if len(solutions) > 1:
                break
        if len(solutions) == 1:
            chosen = list(solutions[0])
            _record_match(
                stage=MatchStage.SPLIT_OR_COMBINED_PAYOUT,
                confidence=MatchConfidence.HIGH,
                method_name="combined_payout_n_to_1",
                chosen_sets=chosen,
                chosen_banks=[b],
                applied_rule="unique_subset_sum_n_to_1",
                evidence_summary=(
                    f"Combined bank deposit INR {b.amount} uniquely equals "
                    f"{', '.join(s.settlement_id for s in chosen)}"
                ),
            )
        elif len(solutions) > 1:
            ambiguous_banks.add(b.event_id)

    # Stage 5b: Split payout (1:N — 1 settlement == 2..MAX_SPLIT_SUBSET bank deposits)
    for s in sorted(list(unmatched_sets.values()), key=lambda x: (x.end_date, x.settlement_id)):
        if s.settlement_id not in unmatched_sets or s.expected_settlement <= Decimal("0"):
            continue
        # Guard against another unmatched settlement with the exact same net payout in window.
        competing_sets = [
            other
            for other in unmatched_sets.values()
            if other.settlement_id != s.settlement_id
            and other.expected_settlement == s.expected_settlement
            and abs((other.end_date - s.end_date).days) <= payout_lag_days + 3
        ]
        if competing_sets:
            ambiguous_sets.add(s.settlement_id)
            ambiguous_sets.update(other.settlement_id for other in competing_sets)
            continue
        eligible_banks = [
            b
            for b in unmatched_banks.values()
            if b.amount > Decimal("0")
            and 0 <= (b.event_date - s.end_date).days <= payout_lag_days + 3
        ]
        if len(eligible_banks) < 2:
            continue
        bank_solutions: list[tuple[CanonicalFinancialEvent, ...]] = []
        upper_r = min(len(eligible_banks), MAX_SPLIT_SUBSET)
        for r in range(2, upper_r + 1):
            for bank_combo in itertools.combinations(eligible_banks, r):
                if sum((b.amount for b in bank_combo), Decimal("0")) == s.expected_settlement:
                    bank_solutions.append(bank_combo)
                    if len(bank_solutions) > 1:
                        break
            if len(bank_solutions) > 1:
                break
        if len(bank_solutions) == 1:
            chosen_b = list(bank_solutions[0])
            _record_match(
                stage=MatchStage.SPLIT_OR_COMBINED_PAYOUT,
                confidence=MatchConfidence.HIGH,
                method_name="split_payout_1_to_n",
                chosen_sets=[s],
                chosen_banks=chosen_b,
                applied_rule="unique_subset_sum_1_to_n",
                evidence_summary=(
                    f"Settlement {s.settlement_id} (INR {s.expected_settlement}) uniquely "
                    f"splits across {len(chosen_b)} bank deposit(s)"
                ),
            )
        elif len(bank_solutions) > 1:
            ambiguous_sets.add(s.settlement_id)

    # Stage 6: Explanatory relationship links (refund -> order, reserve_release -> reserve_withheld)
    relationship_links: list[MatchRecord] = []
    orders_by_id: dict[str, CanonicalFinancialEvent] = {
        e.order_id: e for e in events if e.event_type == EventType.ORDER_SALE and e.order_id
    }
    for evt in events:
        if evt.event_type == EventType.REFUND_REVERSAL and evt.order_id in orders_by_id:
            ord_evt = orders_by_id[evt.order_id]
            match_seq += 1
            relationship_links.append(
                MatchRecord(
                    match_id=f"rel_{run_id[-6:]}_{match_seq:04d}",
                    run_id=run_id,
                    stage=MatchStage.RULE_RELATIONSHIP_INFERENCE,
                    confidence=MatchConfidence.RULE_INFERRED,
                    method_name="refund_to_order_link",
                    expected_amount=ord_evt.amount,
                    matched_amount=evt.amount,
                    amount_variance=Decimal("0"),
                    date_variance_days=(evt.event_date - ord_evt.event_date).days,
                    applied_rule="order_id_exact_link",
                    evidence_summary=(
                        f"Refund {evt.amount} linked to order {evt.order_id} "
                        f"({(evt.event_date - ord_evt.event_date).days} day(s) after order)"
                    ),
                    members=(
                        MatchMember(
                            event_id=ord_evt.event_id,
                            role=MatchMemberRole.ORDER_LINK,
                            allocated_amount=ord_evt.amount,
                        ),
                        MatchMember(
                            event_id=evt.event_id,
                            role=MatchMemberRole.SOURCE_EXPECTED,
                            allocated_amount=evt.amount,
                        ),
                    ),
                )
            )

    # FIFO reserve linking (explanatory only)
    withheld_queue = sorted(
        (e for e in events if e.event_type == EventType.RESERVE_WITHHELD),
        key=lambda e: (e.event_date, e.event_id),
    )
    releases = sorted(
        (e for e in events if e.event_type == EventType.RESERVE_RELEASE),
        key=lambda e: (e.event_date, e.event_id),
    )
    for rel in releases:
        for idx, wh in enumerate(withheld_queue):
            if wh.event_date <= rel.event_date and abs(wh.amount) == abs(rel.amount):
                match_seq += 1
                relationship_links.append(
                    MatchRecord(
                        match_id=f"rel_{run_id[-6:]}_{match_seq:04d}",
                        run_id=run_id,
                        stage=MatchStage.RULE_RELATIONSHIP_INFERENCE,
                        confidence=MatchConfidence.RULE_INFERRED,
                        method_name="reserve_release_to_withheld_fifo",
                        expected_amount=abs(wh.amount),
                        matched_amount=abs(rel.amount),
                        amount_variance=Decimal("0"),
                        date_variance_days=(rel.event_date - wh.event_date).days,
                        applied_rule="reserve_exact_amount_fifo",
                        evidence_summary=(
                            f"Reserve release INR {rel.amount} linked to withheld reserve "
                            f"from {wh.event_date.isoformat()}"
                        ),
                        members=(
                            MatchMember(
                                event_id=wh.event_id,
                                role=MatchMemberRole.SOURCE_EXPECTED,
                                allocated_amount=wh.amount,
                            ),
                            MatchMember(
                                event_id=rel.event_id,
                                role=MatchMemberRole.SOURCE_EXPECTED,
                                allocated_amount=rel.amount,
                            ),
                        ),
                    )
                )
                withheld_queue.pop(idx)
                break

    return MatchingResult(
        matches=matches,
        relationship_links=relationship_links,
        unmatched_settlements=sorted(unmatched_sets.values(), key=lambda s: s.settlement_id),
        unmatched_bank_events=sorted(
            unmatched_banks.values(), key=lambda b: (b.event_date, b.event_id)
        ),
        ambiguous_settlement_ids=frozenset(ambiguous_sets),
        ambiguous_bank_ids=frozenset(ambiguous_banks),
    )

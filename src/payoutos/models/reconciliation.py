"""Reconciliation match records and run summaries."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from payoutos.models.events import utc_now


class MatchStage(StrEnum):
    """Staged deterministic matching levels."""

    EXACT_EXTERNAL_REF = "stage_1_exact_external_ref"
    EXACT_TRANSACTION_ID = "stage_2_exact_transaction_id"
    EXACT_AMOUNT_AND_DATE = "stage_3_exact_amount_and_date"
    AMOUNT_WITH_DATE_WINDOW = "stage_4_amount_with_date_window"
    SPLIT_OR_COMBINED_PAYOUT = "stage_5_split_or_combined_payout"
    RULE_RELATIONSHIP_INFERENCE = "stage_6_rule_relationship_inference"


class MatchConfidence(StrEnum):
    """Determinism classification for a match."""

    EXACT = "exact"
    HIGH = "high"
    RULE_INFERRED = "rule_inferred"


class MatchMemberRole(StrEnum):
    """Role of an event participating in a match."""

    SOURCE_EXPECTED = "source_expected"
    BANK_ACTUAL = "bank_actual"
    ORDER_LINK = "order_link"


class MatchMember(BaseModel):
    """Link between a MatchRecord and a CanonicalFinancialEvent."""

    model_config = ConfigDict(strict=True, frozen=True)

    event_id: str
    role: MatchMemberRole
    allocated_amount: Decimal


class MatchRecord(BaseModel):
    """Explainable, reproducible match linking source events and/or bank deposits."""

    model_config = ConfigDict(strict=True, frozen=True)

    match_id: str
    run_id: str
    stage: MatchStage
    confidence: MatchConfidence
    method_name: str
    expected_amount: Decimal
    matched_amount: Decimal
    amount_variance: Decimal
    date_variance_days: int
    applied_rule: str
    evidence_summary: str
    members: tuple[MatchMember, ...]
    created_at: datetime = Field(default_factory=utc_now)


class SettlementSummary(BaseModel):
    """Component-level conservation check for a single settlement batch."""

    model_config = ConfigDict(strict=True, frozen=True)

    settlement_id: str
    start_date: date
    end_date: date
    expected_deposit_date: date
    gross_credits: Decimal
    refunds_reversals: Decimal
    marketplace_fees: Decimal
    fulfilment_shipping_fees: Decimal
    advertising_deductions: Decimal
    tax_deductions: Decimal
    adjustments: Decimal
    reimbursements: Decimal = Decimal("0")
    promotion_discounts: Decimal = Decimal("0")
    subscription_fees: Decimal = Decimal("0")
    unclassified: Decimal = Decimal("0")
    reserve_withheld: Decimal
    reserve_released: Decimal
    expected_settlement: Decimal
    reported_total_amount: Decimal | None
    internal_variance: Decimal
    external_reference: str | None = None


class ReconciliationRunSummary(BaseModel):
    """Aggregate mathematical summary of one reconciliation run."""

    model_config = ConfigDict(strict=True, frozen=True)

    run_id: str
    period_id: str
    rule_version: str
    imported_events_count: int = Field(ge=0)
    settlement_events_count: int = Field(ge=0)
    order_events_count: int = Field(ge=0)
    bank_events_count: int = Field(ge=0)
    duplicate_files_skipped: int = Field(ge=0)
    duplicate_rows_detected: int = Field(ge=0)
    import_errors_count: int = Field(ge=0)
    total_expected_settlement: Decimal
    total_bank_deposits: Decimal
    total_matched_amount: Decimal
    total_unmatched_settlement_amount: Decimal
    total_unmatched_bank_amount: Decimal
    unexplained_variance: Decimal
    matches_count: int = Field(ge=0)
    exceptions_count: int = Field(ge=0)
    invariants_passed: bool
    invariant_warnings: tuple[str, ...] = ()

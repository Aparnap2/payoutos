"""Exception taxonomy, investigation cases, hypotheses, and human decision records."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from payoutos.models.events import utc_now


class ExceptionClassification(StrEnum):
    """Structured discrepancy taxonomy aligned with PayoutOS PRD."""

    TIMING_DIFFERENCE = "timing_difference"
    RESERVE_WITHHELD = "reserve_withheld"
    RESERVE_RELEASED = "reserve_released"
    REFUND_ADJUSTMENT = "refund_adjustment"
    FEE_DISCREPANCY = "fee_discrepancy"
    MISSING_EVENT = "missing_event"
    DUPLICATE_EVENT = "duplicate_event"
    BANK_MISMATCH = "bank_mismatch"
    POSSIBLE_INCORRECT_DEDUCTION = "possible_incorrect_deduction"
    SETTLEMENT_INTERNAL_VARIANCE = "settlement_internal_variance"
    UNCLASSIFIED = "unclassified"


class CaseState(StrEnum):
    """Lifecycle states for an investigation case."""

    DETECTED = "detected"
    EVIDENCE_GATHERING = "evidence_gathering"
    HYPOTHESIS_GENERATED = "hypothesis_generated"
    HUMAN_REVIEW = "human_review"
    VALIDATED = "validated"
    ACTION_REQUIRED = "action_required"
    SUBMITTED_OR_MONITORED = "submitted_or_monitored"
    RESOLVED = "resolved"
    EXPLAINED_LEGITIMATE = "explained_legitimate"
    NOT_ACTIONABLE = "not_actionable"
    WRITTEN_OFF_WITH_APPROVAL = "written_off_with_approval"


TERMINAL_CASE_STATES: frozenset[CaseState] = frozenset(
    {
        CaseState.RESOLVED,
        CaseState.EXPLAINED_LEGITIMATE,
        CaseState.NOT_ACTIONABLE,
        CaseState.WRITTEN_OFF_WITH_APPROVAL,
    }
)


class EvidenceRole(StrEnum):
    """How a linked source event relates to a case."""

    PRIMARY = "primary"
    SUPPORTING = "supporting"
    CONTRADICTORY = "contradictory"


class EvidenceStrength(StrEnum):
    """Strength of available supporting evidence (not a recovery probability)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CaseEvidenceLink(BaseModel):
    """Source-level traceability pointer from a case to an event and CSV row."""

    model_config = ConfigDict(strict=True, frozen=True)

    event_id: str
    original_filename: str
    source_row_number: int = Field(ge=1)
    evidence_role: EvidenceRole


class CaseHypothesis(BaseModel):
    """Proposed explanation clearly separated from observed financial facts."""

    model_config = ConfigDict(strict=True, frozen=True)

    hypothesis_id: str
    classification: ExceptionClassification
    explanation: str
    evidence_strength: EvidenceStrength
    rule_id: str


class InvestigationCase(BaseModel):
    """Primary product unit: an evidence-backed financial difference requiring review."""

    model_config = ConfigDict(strict=True, frozen=True)

    case_id: str
    run_id: str
    classification: ExceptionClassification
    state: CaseState
    amount_at_issue: Decimal
    currency: str = "INR"
    event_date: date
    age_days: int = Field(ge=0)
    priority_score: Decimal
    title: str
    explanation: str
    uncertainty_note: str
    recommended_next_step: str
    evidence_links: tuple[CaseEvidenceLink, ...]
    hypotheses: tuple[CaseHypothesis, ...] = ()
    created_at: datetime = Field(default_factory=utc_now)


class CaseDecision(BaseModel):
    """Auditable human review decision transitioning an investigation case."""

    model_config = ConfigDict(strict=True, frozen=True)

    decision_id: str
    case_id: str
    reviewer: str
    previous_state: CaseState
    new_state: CaseState
    reason: str
    evidence_note: str
    decided_at: datetime = Field(default_factory=utc_now)

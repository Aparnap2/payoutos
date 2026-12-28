"""Health check and owner report models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class HealthCheckDimension(BaseModel):
    """Single deterministic scoring dimension in the 0-100 Health Check rubric."""

    model_config = ConfigDict(strict=True, frozen=True)

    name: str
    score: int = Field(ge=0)
    max_score: int = Field(gt=0)
    detail: str


class HealthCheckReport(BaseModel):
    """Read-only data-quality and settlement variance snapshot."""

    model_config = ConfigDict(strict=True, frozen=True)

    platform: str = "Amazon India"
    period_start: date | None
    period_end: date | None
    bank_end: date | None
    files_analysed: tuple[str, ...]
    total_score: int = Field(ge=0, le=100)
    readiness_band: str
    dimensions: tuple[HealthCheckDimension, ...]
    warnings: tuple[str, ...]
    gross_settlement_credits: Decimal
    refunds_and_reversals: Decimal
    fees_shipping_adjustments: Decimal
    net_reserve_movement: Decimal
    expected_net_payout: Decimal
    matched_bank_deposits: Decimal
    unmatched_bank_deposits_count: int = Field(ge=0)
    unexplained_variance: Decimal
    duplicate_events_count: int = Field(ge=0)
    recommended_next_steps: tuple[str, ...]

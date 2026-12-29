"""Canonical immutable financial event models and source ingestion records."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(tz=UTC)


class SourceSystem(StrEnum):
    """Supported financial data origins."""

    AMAZON_INDIA = "amazon_india"
    BANK_CSV = "bank_csv"


class FileType(StrEnum):
    """Supported CSV export types."""

    AMAZON_IN_SETTLEMENT = "amazon_in_settlement"
    AMAZON_IN_ORDERS = "amazon_in_orders"
    AMAZON_IN_RETURNS = "amazon_in_returns"
    BANK_STATEMENT = "bank_statement"


class EventType(StrEnum):
    """Canonical financial event categories."""

    ORDER_SALE = "order_sale"
    SETTLEMENT_CREDIT = "settlement_credit"
    REFUND_REVERSAL = "refund_reversal"
    MARKETPLACE_FEE = "marketplace_fee"
    FULFILMENT_SHIPPING_FEE = "fulfilment_shipping_fee"
    ADVERTISING_DEDUCTION = "advertising_deduction"
    TAX_DEDUCTION = "tax_deduction"
    RESERVE_WITHHELD = "reserve_withheld"
    RESERVE_RELEASE = "reserve_release"
    REIMBURSEMENT = "reimbursement"
    PROMOTION_DISCOUNT = "promotion_discount"
    SUBSCRIPTION_FEE = "subscription_fee"
    ADJUSTMENT = "adjustment"
    UNCLASSIFIED = "unclassified"
    SETTLEMENT_TRANSFER = "settlement_transfer"
    BANK_DEPOSIT = "bank_deposit"
    BANK_DEBIT = "bank_debit"


class ReconciliationStatus(StrEnum):
    """Lifecycle status of an event within a reconciliation run."""

    UNRECONCILED = "unreconciled"
    MATCHED = "matched"
    EXCEPTION = "exception"
    IGNORED_INFORMATIONAL = "ignored_informational"


class ImportStatus(StrEnum):
    """Outcome of a CSV file import."""

    IMPORTED = "imported"
    IMPORTED_WITH_WARNINGS = "imported_with_warnings"
    DUPLICATE_SKIPPED = "duplicate_skipped"
    FAILED = "failed"


class SourceFileRecord(BaseModel):
    """Metadata and fingerprint for an imported CSV file."""

    model_config = ConfigDict(strict=True, frozen=True)

    file_id: str
    period_id: str
    file_type: FileType
    adapter_version: str
    original_filename: str
    sha256_hash: str
    row_count: int = Field(ge=0)
    valid_row_count: int = Field(ge=0)
    invalid_row_count: int = Field(ge=0)
    duplicate_row_count: int = Field(ge=0)
    status: ImportStatus
    imported_at: datetime = Field(default_factory=utc_now)


class ImportErrorRecord(BaseModel):
    """Row-level validation or parse error preserving raw evidence."""

    model_config = ConfigDict(strict=True, frozen=True)

    error_id: str
    file_id: str
    original_filename: str
    source_row_number: int = Field(ge=1)
    error_code: str
    message: str
    raw_row_json: str


class CanonicalFinancialEvent(BaseModel):
    """Immutable normalised financial event with Decimal amount and source provenance.

    Example:
        >>> from datetime import date
        >>> from decimal import Decimal
        >>> evt = CanonicalFinancialEvent(
        ...     event_id="evt_001",
        ...     idempotency_key="abc123",
        ...     run_id="run_001",
        ...     source_system=SourceSystem.AMAZON_INDIA,
        ...     source_file_id="file_001",
        ...     original_filename="settlement.csv",
        ...     source_row_number=2,
        ...     event_type=EventType.MARKETPLACE_FEE,
        ...     event_date=date(2026, 12, 1),
        ...     amount=Decimal("-125.50"),
        ...     description="Referral fee",
        ...     raw_payload_json="{}",
        ... )
        >>> evt.currency
        'INR'
    """

    model_config = ConfigDict(strict=True, frozen=True)

    event_id: str
    idempotency_key: str
    run_id: str
    source_system: SourceSystem
    source_file_id: str
    original_filename: str
    source_row_number: int = Field(ge=1)
    event_type: EventType
    external_reference: str | None = None
    order_id: str | None = None
    settlement_id: str | None = None
    transaction_id: str | None = None
    event_date: date
    posted_date: date | None = None
    amount: Decimal
    currency: Literal["INR"] = "INR"
    description: str
    status: ReconciliationStatus = ReconciliationStatus.UNRECONCILED
    raw_payload_json: str
    reported_total_amount: Decimal | None = None

    @field_validator("amount", "reported_total_amount", mode="after")
    @classmethod
    def reject_non_finite_decimal(cls, value: Decimal | None) -> Decimal | None:
        """Ensure monetary values are finite Decimals."""
        if value is not None and not value.is_finite():
            raise ValueError("Monetary amount must be a finite Decimal")
        return value

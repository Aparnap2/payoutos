"""Base types for CSV adapters."""

from __future__ import annotations

from dataclasses import dataclass

from payoutos.models import CanonicalFinancialEvent, FileType, ImportErrorRecord


@dataclass(frozen=True)
class ParseResult:
    """Structured output returned by every CSV adapter."""

    file_type: FileType
    adapter_version: str
    row_count: int
    events: list[CanonicalFinancialEvent]
    errors: list[ImportErrorRecord]
    detected_columns: tuple[str, ...]
    required_columns_matched: int
    required_columns_total: int

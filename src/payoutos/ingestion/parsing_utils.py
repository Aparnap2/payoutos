"""Safe CSV, date, and Decimal parsing helpers."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB safeguard

SUPPORTED_DATE_FORMATS: tuple[str, ...] = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
)


class CsvIngestionError(ValueError):
    """Raised when a CSV file fails structural or size safety validation."""


def ensure_safe_file(path: Path, max_bytes: int = DEFAULT_MAX_FILE_BYTES) -> None:
    """Validate that input path exists, is a regular file, and stays within size limits."""
    if not path.exists():
        raise CsvIngestionError(f"File not found: {path}")
    if not path.is_file():
        raise CsvIngestionError(f"Path is not a file: {path}")
    size = path.stat().st_size
    if size == 0:
        raise CsvIngestionError(f"CSV file is empty: {path}")
    if size > max_bytes:
        raise CsvIngestionError(
            f"CSV file exceeds maximum allowed size ({size} bytes > {max_bytes} bytes): {path}"
        )


def parse_decimal(raw: str | None) -> Decimal:
    """Parse a currency string strictly into a finite Decimal (never float)."""
    if raw is None:
        raise ValueError("Missing monetary value")
    cleaned = raw.strip().replace(",", "").replace("₹", "").replace("INR", "").strip()
    if not cleaned:
        raise ValueError("Blank monetary value")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal amount: {raw!r}") from exc
    if not value.is_finite():
        raise ValueError(f"Non-finite decimal amount: {raw!r}")
    return value


def parse_date(raw: str | None) -> date:
    """Parse common ISO and Indian date strings (including ISO timestamps)."""
    if raw is None:
        raise ValueError("Missing date value")
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Blank date value")
    # Handle ISO 8601 datetime strings like 2026-12-01T14:22:00Z or '2026-12-01 10:00:00'
    date_part = cleaned.split("T", 1)[0].split(" ", 1)[0].strip()
    for fmt in SUPPORTED_DATE_FORMATS:
        try:
            return datetime.strptime(date_part, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format: {raw!r}")


def detect_delimiter(header_line: str) -> str:
    """Detect tab vs comma delimiter from a file's header line."""
    return "\t" if header_line.count("\t") > header_line.count(",") else ","


def normalise_header(header: str) -> str:
    """Normalise CSV header name for resilient alias lookup."""
    return header.strip().lstrip("\ufeff").lower().replace("_", "-").replace(" ", "-")


def pick_field(row: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    """Return first matching non-empty string value from normalised row aliases."""
    for alias in aliases:
        value = row.get(alias)
        if value is not None:
            stripped = value.strip()
            if stripped:
                return stripped
    return None

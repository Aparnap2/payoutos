"""Bank statement CSV adapter supporting signed amount or split debit/credit columns."""

from __future__ import annotations

import csv
import json
import uuid
from decimal import Decimal
from pathlib import Path

from payoutos.ingestion.adapters.base import ParseResult
from payoutos.ingestion.fingerprint import build_idempotency_key, deterministic_event_id
from payoutos.ingestion.parsing_utils import (
    CsvIngestionError,
    detect_delimiter,
    ensure_safe_file,
    normalise_header,
    parse_date,
    parse_decimal,
    pick_field,
)
from payoutos.models import (
    CanonicalFinancialEvent,
    EventType,
    FileType,
    ImportErrorRecord,
    SourceSystem,
)

ADAPTER_VERSION = "bank_csv_v0.1"

DATE_ALIASES = ("date", "txn-date", "transaction-date", "value-date")
DESC_ALIASES = ("description", "narration", "particulars", "remarks")
REF_ALIASES = ("reference", "utr", "ref-no", "chq-ref-no", "external-reference")
AMOUNT_ALIASES = ("amount", "txn-amount")
CREDIT_ALIASES = ("credit", "deposit", "credit-amount")
DEBIT_ALIASES = ("debit", "withdrawal", "debit-amount")


def parse_bank_csv(
    path: Path,
    file_id: str,
    run_id: str,
) -> ParseResult:
    """Parse a bank statement CSV into canonical BANK_DEPOSIT / BANK_DEBIT events."""
    ensure_safe_file(path)
    events: list[CanonicalFinancialEvent] = []
    errors: list[ImportErrorRecord] = []
    row_count = 0

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        header_line = handle.readline()
        delimiter = detect_delimiter(header_line)
        handle.seek(0)
        reader = csv.DictReader(handle, delimiter=delimiter)
        if not reader.fieldnames:
            raise CsvIngestionError(f"CSV file has no header row: {path}")

        norm_map = {orig: normalise_header(orig) for orig in reader.fieldnames}
        detected = tuple(norm_map.values())

        has_date = any(a in detected for a in DATE_ALIASES)
        has_desc = any(a in detected for a in DESC_ALIASES)
        has_amount = any(a in detected for a in AMOUNT_ALIASES)
        has_split = any(a in detected for a in CREDIT_ALIASES) or any(
            a in detected for a in DEBIT_ALIASES
        )
        matched_req = int(has_date) + int(has_desc) + int(has_amount or has_split)
        missing: list[str] = []
        if not has_date:
            missing.append("date")
        if not has_desc:
            missing.append("description/narration")
        if not (has_amount or has_split):
            missing.append("amount (or credit/debit)")
        if missing:
            raise CsvIngestionError(
                f"Bank CSV {path.name} missing required column(s): {', '.join(missing)}"
            )

        for row_num, raw_row in enumerate(reader, start=2):
            if raw_row is None or all(
                (v is None or not str(v).strip()) for v in raw_row.values()
            ):
                continue
            row_count += 1
            row = {norm_map[k]: (v or "").strip() for k, v in raw_row.items() if k is not None}
            raw_json = json.dumps(raw_row, ensure_ascii=False)

            try:
                txn_date = parse_date(pick_field(row, DATE_ALIASES))
                description = pick_field(row, DESC_ALIASES) or "Bank transaction"
                ext_ref = pick_field(row, REF_ALIASES)
                currency = (pick_field(row, ("currency",)) or "INR").upper()
                if currency != "INR":
                    raise ValueError(f"Unsupported currency {currency!r}; v0.1 supports INR only")

                raw_amt = pick_field(row, AMOUNT_ALIASES)
                if raw_amt is not None:
                    amount = parse_decimal(raw_amt)
                else:
                    credit_raw = pick_field(row, CREDIT_ALIASES)
                    debit_raw = pick_field(row, DEBIT_ALIASES)
                    credit = parse_decimal(credit_raw) if credit_raw else Decimal("0")
                    debit = parse_decimal(debit_raw) if debit_raw else Decimal("0")
                    if credit == Decimal("0") and debit == Decimal("0"):
                        raise ValueError("Both credit and debit are empty or zero")
                    amount = credit - abs(debit)

                event_type = (
                    EventType.BANK_DEPOSIT if amount >= Decimal("0") else EventType.BANK_DEBIT
                )
                idem_key = build_idempotency_key(
                    FileType.BANK_STATEMENT.value,
                    ext_ref,
                    txn_date.isoformat(),
                    str(amount),
                    description,
                )
                events.append(
                    CanonicalFinancialEvent(
                        event_id=deterministic_event_id(idem_key, prefix="bnk"),
                        idempotency_key=idem_key,
                        run_id=run_id,
                        source_system=SourceSystem.BANK_CSV,
                        source_file_id=file_id,
                        original_filename=path.name,
                        source_row_number=row_num,
                        event_type=event_type,
                        external_reference=ext_ref,
                        event_date=txn_date,
                        amount=amount,
                        currency="INR",
                        description=description,
                        raw_payload_json=raw_json,
                    )
                )
            except ValueError as exc:
                errors.append(
                    ImportErrorRecord(
                        error_id=f"err_{uuid.uuid4().hex[:10]}",
                        file_id=file_id,
                        original_filename=path.name,
                        source_row_number=row_num,
                        error_code="INVALID_ROW",
                        message=str(exc),
                        raw_row_json=raw_json,
                    )
                )

    return ParseResult(
        file_type=FileType.BANK_STATEMENT,
        adapter_version=ADAPTER_VERSION,
        row_count=row_count,
        events=events,
        errors=errors,
        detected_columns=detected,
        required_columns_matched=matched_req,
        required_columns_total=3,
    )

"""Amazon India Orders CSV adapter (informational lifecycle events)."""

from __future__ import annotations

import csv
import json
import uuid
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
    ReconciliationStatus,
    SourceSystem,
)

ADAPTER_VERSION = "amazon_in_orders_v0.1"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "order_id": ("amazon-order-id", "order-id"),
    "purchase_date": ("purchase-date", "order-date"),
    "item_price": ("item-price", "order-total", "amount"),
}


def parse_amazon_in_orders(
    path: Path,
    file_id: str,
    run_id: str,
) -> ParseResult:
    """Parse Amazon India orders CSV into informational CanonicalFinancialEvents."""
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
        matched_req = sum(
            1 for aliases in REQUIRED_COLUMNS.values() if any(a in detected for a in aliases)
        )
        missing = [
            name
            for name, aliases in REQUIRED_COLUMNS.items()
            if not any(a in detected for a in aliases)
        ]
        if missing:
            raise CsvIngestionError(
                f"Orders CSV {path.name} missing required column(s): {', '.join(missing)}"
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
                order_id = pick_field(row, REQUIRED_COLUMNS["order_id"])
                if not order_id:
                    raise ValueError("Missing amazon-order-id")
                purchase_date = parse_date(pick_field(row, REQUIRED_COLUMNS["purchase_date"]))
                amount = parse_decimal(pick_field(row, REQUIRED_COLUMNS["item_price"]))
                currency = (pick_field(row, ("currency",)) or "INR").upper()
                if currency != "INR":
                    raise ValueError(f"Unsupported currency {currency!r}; v0.1 supports INR only")
                order_status = pick_field(row, ("order-status", "status")) or "Unknown"
                channel = pick_field(row, ("fulfillment-channel",)) or ""
                desc = f"Order {order_status}" + (f" ({channel})" if channel else "")

                idem_key = build_idempotency_key(
                    FileType.AMAZON_IN_ORDERS.value,
                    order_id,
                    purchase_date.isoformat(),
                    str(amount),
                    order_status,
                )
                events.append(
                    CanonicalFinancialEvent(
                        event_id=deterministic_event_id(idem_key, prefix="ord"),
                        idempotency_key=idem_key,
                        run_id=run_id,
                        source_system=SourceSystem.AMAZON_INDIA,
                        source_file_id=file_id,
                        original_filename=path.name,
                        source_row_number=row_num,
                        event_type=EventType.ORDER_SALE,
                        order_id=order_id,
                        event_date=purchase_date,
                        amount=amount,
                        currency="INR",
                        description=desc,
                        status=ReconciliationStatus.IGNORED_INFORMATIONAL,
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
        file_type=FileType.AMAZON_IN_ORDERS,
        adapter_version=ADAPTER_VERSION,
        row_count=row_count,
        events=events,
        errors=errors,
        detected_columns=detected,
        required_columns_matched=matched_req,
        required_columns_total=len(REQUIRED_COLUMNS),
    )

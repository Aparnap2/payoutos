"""Amazon India V2 flat-file settlement report CSV adapter.

NOTE: Built against documented Amazon settlement column conventions and clearly
labelled synthetic fixtures. Validate column aliases against real redacted
Amazon India Seller Central exports before production use.
"""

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

ADAPTER_VERSION = "amazon_in_settlement_v0.1"

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "settlement_id": ("settlement-id", "settlementid"),
    "posted_date": ("posted-date", "posted-date-time", "event-date", "deposit-date"),
    "amount": ("amount", "item-amount"),
}

ALIASES: dict[str, tuple[str, ...]] = {
    "settlement_id": ("settlement-id", "settlementid"),
    "settlement_start_date": ("settlement-start-date",),
    "settlement_end_date": ("settlement-end-date",),
    "deposit_date": ("deposit-date",),
    "total_amount": ("total-amount",),
    "currency": ("currency",),
    "transaction_type": ("transaction-type",),
    "order_id": ("order-id", "amazon-order-id"),
    "transaction_id": ("transaction-id", "adjustment-id", "shipment-id"),
    "external_reference": ("external-reference", "utr", "transfer-ref", "payout-ref"),
    "amount_type": ("amount-type",),
    "amount_description": ("amount-description", "description"),
    "amount": ("amount", "item-amount"),
    "posted_date": ("posted-date", "posted-date-time", "event-date"),
}


def classify_settlement_event_type(
    transaction_type: str,
    amount_type: str,
    description: str,
    amount: Decimal,
) -> EventType:
    """Deterministically map Amazon settlement fields into a canonical EventType."""
    tt = transaction_type.strip().lower()
    at = amount_type.strip().lower()
    desc = description.strip().lower()
    combined = f"{tt} {at} {desc}"

    if "reserve" in combined:
        return EventType.RESERVE_WITHHELD if amount < Decimal("0") else EventType.RESERVE_RELEASE
    if "reimbursement" in combined:
        return EventType.REIMBURSEMENT
    if at == "promotion":
        return EventType.PROMOTION_DISCOUNT
    if (
        tt == "other-transaction"
        and at == "other-transaction"
        and desc == "subscription fee"
    ):
        return EventType.SUBSCRIPTION_FEE
    if tt == "refund":
        if at == "itemfees" and desc in {"commission", "refundcommission"}:
            return EventType.REFUND_REVERSAL
        if at == "itemprice" and desc in {"principal", "refund principal"}:
            return EventType.REFUND_REVERSAL

    # Collect all matching candidate rules; 0 matches or >1 conflicting matches
    # must escalate to UNCLASSIFIED for human review instead of silently guessing.
    matched: set[EventType] = set()
    is_shipping_credit = (
        tt == "order" and at == "itemprice" and "shipping" in desc and amount > Decimal("0")
    )

    if "chargeback" in combined or "reversal" in combined:
        matched.add(EventType.REFUND_REVERSAL)
    if any(k in combined for k in ("advertising", "sponsored", "cost of advertising")):
        matched.add(EventType.ADVERTISING_DEDUCTION)
    if any(k in combined for k in ("tcs", "tds", "tax", "igst", "cgst", "sgst", "gst")):
        matched.add(EventType.TAX_DEDUCTION)
    if (
        any(
            k in combined
            for k in ("fba", "easy ship", "shipping", "weight handling", "pick & pack", "storage")
        )
        and not is_shipping_credit
    ):
        if "shipping" in at and amount > Decimal("0"):
            matched.add(EventType.SETTLEMENT_CREDIT)
        else:
            matched.add(EventType.FULFILMENT_SHIPPING_FEE)
    if any(k in combined for k in ("commission", "referral", "closing fee")) or (
        "itemfees" in at and EventType.FULFILMENT_SHIPPING_FEE not in matched
    ):
        matched.add(EventType.MARKETPLACE_FEE)
    if tt == "order" and at == "itemprice" and amount > Decimal("0"):
        matched.add(EventType.SETTLEMENT_CREDIT)

    if len(matched) == 1:
        return next(iter(matched))
    return EventType.UNCLASSIFIED


def parse_amazon_in_settlement(
    path: Path,
    file_id: str,
    run_id: str,
) -> ParseResult:
    """Parse an Amazon India settlement CSV into canonical financial events."""
    ensure_safe_file(path)
    events: list[CanonicalFinancialEvent] = []
    errors: list[ImportErrorRecord] = []
    row_count = 0
    seen_header_totals: dict[str, Decimal] = {}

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
                f"Settlement CSV {path.name} missing required column(s): {', '.join(missing)}"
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
                settlement_id = pick_field(row, ALIASES["settlement_id"])
                if not settlement_id:
                    raise ValueError("Missing settlement-id")

                total_raw = pick_field(row, ALIASES["total_amount"])
                if total_raw is not None:
                    parsed_total = parse_decimal(total_raw)
                    existing_total = seen_header_totals.get(settlement_id)
                    if existing_total is not None and existing_total != parsed_total:
                        errors.append(
                            ImportErrorRecord(
                                error_id=f"err_{uuid.uuid4().hex[:10]}",
                                file_id=file_id,
                                original_filename=path.name,
                                source_row_number=row_num,
                                error_code="CONFLICTING_HEADER_TOTAL",
                                message=(
                                    f"Conflicting total-amount for {settlement_id}: "
                                    f"{parsed_total} vs earlier {existing_total}"
                                ),
                                raw_row_json=raw_json,
                            )
                        )
                    else:
                        seen_header_totals[settlement_id] = parsed_total

                currency = (pick_field(row, ALIASES["currency"]) or "INR").upper()
                if currency != "INR":
                    raise ValueError(f"Unsupported currency {currency!r}; v0.1 supports INR only")

                # Skip settlement header-only summary rows ONLY when total-amount is present.
                raw_amount = pick_field(row, ALIASES["amount"])
                if raw_amount is None:
                    if total_raw is not None:
                        continue
                    raise ValueError("Missing monetary amount")

                amount = parse_decimal(raw_amount)
                posted_raw = pick_field(row, ALIASES["posted_date"])
                deposit_raw = pick_field(row, ALIASES["deposit_date"])
                event_date = parse_date(posted_raw or deposit_raw)
                posted_date = parse_date(posted_raw) if posted_raw else None

                tx_type = pick_field(row, ALIASES["transaction_type"]) or ""
                amt_type = pick_field(row, ALIASES["amount_type"]) or ""
                desc = (
                    pick_field(row, ALIASES["amount_description"])
                    or amt_type
                    or tx_type
                    or "Settlement line item"
                )
                order_id = pick_field(row, ALIASES["order_id"])
                tx_id = pick_field(row, ALIASES["transaction_id"])
                ext_ref = pick_field(row, ALIASES["external_reference"])
                event_type = classify_settlement_event_type(tx_type, amt_type, desc, amount)

                idem_key = build_idempotency_key(
                    FileType.AMAZON_IN_SETTLEMENT.value,
                    settlement_id,
                    tx_id,
                    order_id,
                    tx_type,
                    amt_type,
                    desc,
                    event_date.isoformat(),
                    str(amount),
                )
                evt_id = deterministic_event_id(idem_key, prefix="set")
                events.append(
                    CanonicalFinancialEvent(
                        event_id=evt_id,
                        idempotency_key=idem_key,
                        run_id=run_id,
                        source_system=SourceSystem.AMAZON_INDIA,
                        source_file_id=file_id,
                        original_filename=path.name,
                        source_row_number=row_num,
                        event_type=event_type,
                        external_reference=ext_ref,
                        order_id=order_id,
                        settlement_id=settlement_id,
                        transaction_id=tx_id,
                        event_date=event_date,
                        posted_date=posted_date,
                        amount=amount,
                        currency="INR",
                        description=desc,
                        raw_payload_json=raw_json,
                        reported_total_amount=seen_header_totals.get(settlement_id),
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

    # Backfill reported header total across all rows of a settlement, even if the
    # summary/header-only row appeared at the end of the CSV.
    if seen_header_totals:
        events = [
            e.model_copy(
                update={"reported_total_amount": seen_header_totals[e.settlement_id]}
            )
            if e.settlement_id in seen_header_totals
            and e.reported_total_amount is None
            else e
            for e in events
        ]

    return ParseResult(
        file_type=FileType.AMAZON_IN_SETTLEMENT,
        adapter_version=ADAPTER_VERSION,
        row_count=row_count,
        events=events,
        errors=errors,
        detected_columns=detected,
        required_columns_matched=matched_req,
        required_columns_total=len(REQUIRED_COLUMNS),
    )

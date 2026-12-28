"""Unit tests for CSV parsing, validation, and Decimal/date safety."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from payoutos.ingestion.adapters.amazon_in_orders import parse_amazon_in_orders
from payoutos.ingestion.adapters.amazon_in_settlement import parse_amazon_in_settlement
from payoutos.ingestion.adapters.bank_csv import parse_bank_csv
from payoutos.ingestion.parsing_utils import CsvIngestionError, parse_date, parse_decimal
from payoutos.models import EventType


def test_parse_decimal_handles_indian_formatting_without_float() -> None:
    assert parse_decimal("₹1,23,456.78") == Decimal("123456.78")
    assert parse_decimal("-4,850.50") == Decimal("-4850.50")
    assert parse_decimal("INR 0.10") + parse_decimal("INR 0.20") == Decimal("0.30")


@pytest.mark.parametrize("bad_value", ["", "   ", "NaN", "Infinity", "abc", None])
def test_parse_decimal_rejects_invalid_and_non_finite(bad_value: str | None) -> None:
    with pytest.raises(ValueError):
        parse_decimal(bad_value)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-01", date(2026, 12, 1)),
        ("2026-12-01T14:22:00Z", date(2026, 12, 1)),
        ("01-12-2026", date(2026, 12, 1)),
        ("01/12/2026", date(2026, 12, 1)),
        ("01.12.2026", date(2026, 12, 1)),
    ],
)
def test_parse_date_supported_formats(raw: str, expected: date) -> None:
    assert parse_date(raw) == expected


def test_empty_csv_raises_ingestion_error(tmp_path: Path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(CsvIngestionError, match="empty"):
        parse_bank_csv(empty, file_id="f1", run_id="r1")


def test_missing_required_columns_raises_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad_settlement.csv"
    bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(CsvIngestionError, match="missing required column"):
        parse_amazon_in_settlement(bad, file_id="f1", run_id="r1")


def test_unsupported_currency_captured_as_row_error(tmp_path: Path) -> None:
    csv_path = tmp_path / "usd_settlement.csv"
    csv_path.write_text(
        "settlement-id,posted-date,amount,currency,amount-description\n"
        "SET-1,2026-12-01,100.00,USD,Principal\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_settlement(csv_path, file_id="f1", run_id="r1")
    assert len(res.events) == 0
    assert len(res.errors) == 1
    assert "USD" in res.errors[0].message


def test_bank_csv_supports_split_credit_debit_columns(tmp_path: Path) -> None:
    csv_path = tmp_path / "split_bank.csv"
    csv_path.write_text(
        "Date,Narration,Credit,Debit,UTR\n"
        "01-12-2026,AMAZON PAYOUT,5000.00,,UTR999\n"
        "02-12-2026,BANK CHARGE,,120.50,CHG001\n",
        encoding="utf-8",
    )
    res = parse_bank_csv(csv_path, file_id="f1", run_id="r1")
    assert len(res.errors) == 0
    assert res.events[0].event_type == EventType.BANK_DEPOSIT
    assert res.events[0].amount == Decimal("5000.00")
    assert res.events[1].event_type == EventType.BANK_DEBIT
    assert res.events[1].amount == Decimal("-120.50")


def test_orders_parser_marks_informational(tmp_path: Path) -> None:
    csv_path = tmp_path / "orders.csv"
    csv_path.write_text(
        "amazon-order-id,purchase-date,order-status,item-price\n"
        "402-111,2026-12-01,Shipped,1999.00\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_orders(csv_path, file_id="f1", run_id="r1")
    assert len(res.errors) == 0
    assert res.events[0].event_type == EventType.ORDER_SALE
    assert res.events[0].amount == Decimal("1999.00")

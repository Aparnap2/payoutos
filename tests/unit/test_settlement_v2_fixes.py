"""Regression tests for Amazon V2 settlement TSV parsing and classification fixes."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from payoutos.engine.service import execute_reconciliation
from payoutos.ingestion.adapters.amazon_in_orders import parse_amazon_in_orders
from payoutos.ingestion.adapters.amazon_in_settlement import (
    classify_settlement_event_type,
    parse_amazon_in_settlement,
)
from payoutos.models import EventType, ExceptionClassification

FIXTURE_INR_TSV = (
    Path(__file__).resolve().parent.parent / "fixtures" / "amazon-v2-settlement-sample-inr.tsv"
)


def _tsv_to_csv_text(tsv_text: str) -> str:
    """Convert tab-delimited text into comma-delimited text preserving fields."""
    import csv
    import io

    reader = csv.reader(io.StringIO(tsv_text), delimiter="\t")
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=",", lineterminator="\n")
    for row in reader:
        writer.writerow(row)
    return buf.getvalue()


def test_settlement_tsv_and_csv_produce_identical_events(tmp_path: Path) -> None:
    tsv_text = FIXTURE_INR_TSV.read_text(encoding="utf-8")
    csv_path = tmp_path / "amazon-v2-settlement-sample-inr.csv"
    csv_path.write_text(_tsv_to_csv_text(tsv_text), encoding="utf-8")

    tsv_res = parse_amazon_in_settlement(FIXTURE_INR_TSV, file_id="f_tsv", run_id="r_test")
    csv_res = parse_amazon_in_settlement(csv_path, file_id="f_csv", run_id="r_test")

    assert tsv_res.row_count == 50
    assert len(tsv_res.errors) == 0
    assert len(tsv_res.events) == 49
    assert tsv_res.row_count == csv_res.row_count
    assert len(tsv_res.errors) == len(csv_res.errors)

    def _comparable(res_events: list[object]) -> list[dict[str, object]]:
        out: list[dict[str, object]] = []
        for evt in res_events:
            d = evt.model_dump()  # type: ignore[attr-defined]
            d.pop("source_file_id", None)
            d.pop("original_filename", None)
            out.append(d)
        return out

    assert _comparable(tsv_res.events) == _comparable(csv_res.events)


def test_orders_tsv_and_csv_produce_identical_events(tmp_path: Path) -> None:
    rows = (
        "amazon-order-id\tpurchase-date\torder-status\titem-price\tcurrency\tfulfillment-channel\n"
        "402-1111111-2222222\t2026-11-03\tShipped\t119.00\tINR\tAFN\n"
    )
    tsv_path = tmp_path / "orders.tsv"
    csv_path = tmp_path / "orders.csv"
    tsv_path.write_text(rows, encoding="utf-8")
    csv_path.write_text(_tsv_to_csv_text(rows), encoding="utf-8")

    tsv_res = parse_amazon_in_orders(tsv_path, file_id="f_tsv", run_id="r_test")
    csv_res = parse_amazon_in_orders(csv_path, file_id="f_csv", run_id="r_test")

    assert len(tsv_res.errors) == 0
    assert len(tsv_res.events) == 1
    assert tsv_res.events[0].order_id == csv_res.events[0].order_id
    assert tsv_res.events[0].amount == csv_res.events[0].amount
    assert tsv_res.events[0].event_id == csv_res.events[0].event_id


def test_positive_order_itemprice_shipping_is_settlement_credit() -> None:
    assert (
        classify_settlement_event_type("Order", "ItemPrice", "Shipping", Decimal("9.95"))
        == EventType.SETTLEMENT_CREDIT
    )


def test_real_shipping_fees_remain_fulfilment_shipping_fee() -> None:
    assert (
        classify_settlement_event_type(
            "Order", "ItemFees", "FBAPerUnitFulfillmentFee", Decimal("-10.90")
        )
        == EventType.FULFILMENT_SHIPPING_FEE
    )
    assert (
        classify_settlement_event_type("Order", "ItemFees", "Shipping", Decimal("-9.95"))
        == EventType.FULFILMENT_SHIPPING_FEE
    )
    assert (
        classify_settlement_event_type(
            "Order", "ItemFees", "ShippingHB", Decimal("-9.95")
        )
        == EventType.FULFILMENT_SHIPPING_FEE
    )


def test_reversal_reimbursement_is_classified_as_reimbursement() -> None:
    assert (
        classify_settlement_event_type(
            "other-transaction",
            "FBA Inventory Reimbursement",
            "REVERSAL_REIMBURSEMENT",
            Decimal("18.20"),
        )
        == EventType.REIMBURSEMENT
    )


def test_inr_v2_sample_reconciles_to_298_94_and_raises_reserve_case(tmp_path: Path) -> None:
    bank_csv = tmp_path / "bank.csv"
    bank_csv.write_text(
        "date,description,reference,amount,currency\n"
        "2026-11-17,AMAZON SETTLEMENT 23871459021,,298.94,INR\n",
        encoding="utf-8",
    )
    bundle = execute_reconciliation(
        workspace_path=tmp_path / "ws.db",
        period_id="au-v2-inr-sample",
        settlement_csv=FIXTURE_INR_TSV,
        bank_csv=bank_csv,
        as_of_date=date(2026, 11, 18),
    )

    assert bundle.summary.invariants_passed is True
    assert bundle.summary.import_errors_count == 0
    assert bundle.summary.total_expected_settlement == Decimal("298.94")
    assert bundle.summary.total_matched_amount == Decimal("298.94")
    assert bundle.summary.unexplained_variance == Decimal("0.00")

    reserve_cases = [
        c for c in bundle.cases if c.classification == ExceptionClassification.RESERVE_WITHHELD
    ]
    assert len(reserve_cases) == 1
    assert reserve_cases[0].amount_at_issue == Decimal("120.00")


def test_aud_v2_sample_is_still_rejected(tmp_path: Path) -> None:
    aud_text = FIXTURE_INR_TSV.read_text(encoding="utf-8").replace("\tINR\t", "\tAUD\t")
    aud_path = tmp_path / "amazon-v2-settlement-sample-aud.tsv"
    aud_path.write_text(aud_text, encoding="utf-8")

    res = parse_amazon_in_settlement(aud_path, file_id="f_aud", run_id="r_test")
    assert len(res.events) == 0
    assert len(res.errors) == 50
    assert all("AUD" in err.message for err in res.errors)


def test_inr_v2_sample_event_types_and_health_check_conservation(tmp_path: Path) -> None:
    from payoutos.engine.health_check import compute_health_check
    from payoutos.ingestion.adapters.bank_csv import parse_bank_csv

    bank_csv = tmp_path / "bank.csv"
    bank_csv.write_text(
        "date,description,reference,amount,currency\n"
        "2026-11-17,AMAZON SETTLEMENT 23871459021,,298.94,INR\n",
        encoding="utf-8",
    )
    s_res = parse_amazon_in_settlement(FIXTURE_INR_TSV, file_id="f_s", run_id="r_test")
    b_res = parse_bank_csv(bank_csv, file_id="f_b", run_id="r_test")

    assert all(isinstance(e.amount, Decimal) for e in s_res.events)
    shipping_credits = [e for e in s_res.events if e.description == "Shipping" and e.amount > 0]
    assert len(shipping_credits) == 2
    assert all(e.event_type == EventType.SETTLEMENT_CREDIT for e in shipping_credits)

    reimbursements = [e for e in s_res.events if e.description == "REVERSAL_REIMBURSEMENT"]
    assert len(reimbursements) == 1
    assert reimbursements[0].event_type == EventType.REIMBURSEMENT
    assert reimbursements[0].amount == Decimal("18.20")

    hc = compute_health_check(s_res, b_res, files_analysed=(FIXTURE_INR_TSV.name, bank_csv.name))
    assert (
        hc.gross_settlement_credits
        + hc.refunds_and_reversals
        + hc.fees_shipping_adjustments
        + hc.net_reserve_movement
        == hc.expected_net_payout
    )
    assert hc.expected_net_payout == Decimal("298.94")
    assert hc.unexplained_variance == Decimal("0.00")


def test_negative_promotion_is_promotion_discount_not_settlement_credit() -> None:
    assert (
        classify_settlement_event_type("Order", "Promotion", "Principal", Decimal("-5.00"))
        == EventType.PROMOTION_DISCOUNT
    )


def test_promotion_excluded_from_gross_credits_and_fee_cap(tmp_path: Path) -> None:
    from payoutos.engine.classifier import build_investigation_cases
    from payoutos.engine.invariants import summarize_settlements
    from payoutos.engine.matcher import run_staged_matching

    csv_path = tmp_path / "promo_fee.csv"
    csv_path.write_text(
        "settlement-id,posted-date,transaction-type,order-id,amount-type,"
        "amount-description,amount,currency\n"
        "SET-P,2026-11-08,Order,ORD-1,ItemPrice,Principal,50.00,INR\n"
        "SET-P,2026-11-08,Order,ORD-1,Promotion,Principal,-15.00,INR\n"
        "SET-P,2026-11-08,Order,ORD-1,ItemFees,Commission,-8.00,INR\n",
        encoding="utf-8",
    )
    res = parse_amazon_in_settlement(csv_path, file_id="f_p", run_id="r_p")
    assert len(res.errors) == 0
    summary = summarize_settlements(res.events)[0]
    # Gross credits must stay 50.00 (not shrunk to 35.00 by -15.00 promotion).
    assert summary.gross_credits == Decimal("50.00")
    assert summary.promotion_discounts == Decimal("-15.00")
    # Net expected settlement must still equal 50 - 15 - 8 = 27.00.
    assert summary.expected_settlement == Decimal("27.00")
    # 20% fee cap on pre-promotion gross 50.00 is 10.00 -> -8.00 fee must NOT trigger fee case.
    # (If promotion shrunk credits_by_order to 35.00, cap would be 7.00 and raise a false case.)
    matching = run_staged_matching(res.events, [summary], run_id="r_p")
    cases = build_investigation_cases(
        res.events, [summary], matching, [], run_id="r_p", as_of_date=date(2026, 11, 10)
    )
    assert not any(c.classification == ExceptionClassification.FEE_DISCREPANCY for c in cases)


def test_overlapping_and_unknown_rows_are_unclassified() -> None:
    # Overlapping rule matches -> UNCLASSIFIED (for human review, never guessed)
    assert (
        classify_settlement_event_type(
            "Order", "ItemFees", "ShippingChargeback", Decimal("-9.95")
        )
        == EventType.UNCLASSIFIED
    )
    assert (
        classify_settlement_event_type("Order", "ItemPrice", "Tax", Decimal("3.29"))
        == EventType.UNCLASSIFIED
    )
    assert (
        classify_settlement_event_type("Order", "MysteryType", "SomethingNew", Decimal("12.00"))
        == EventType.UNCLASSIFIED
    )


def test_fixture_rows_21_22_are_refund_reversal_and_row_47_is_subscription_fee() -> None:
    res = parse_amazon_in_settlement(FIXTURE_INR_TSV, file_id="f_rows", run_id="r_rows")
    by_row = {e.source_row_number: e for e in res.events}

    # Row 21: Refund / ItemFees / Commission (+5.99)
    assert by_row[21].event_type == EventType.REFUND_REVERSAL
    assert by_row[21].amount == Decimal("5.99")
    # Row 22: Refund / ItemFees / RefundCommission (-1.20)
    assert by_row[22].event_type == EventType.REFUND_REVERSAL
    assert by_row[22].amount == Decimal("-1.20")
    # Row 47: other-transaction / other-transaction / Subscription Fee (-49.95)
    assert by_row[47].event_type == EventType.SUBSCRIPTION_FEE
    assert by_row[47].amount == Decimal("-49.95")
    # Row 32: Order / ItemPrice / Tax (+3.29) stays UNCLASSIFIED
    assert by_row[32].event_type == EventType.UNCLASSIFIED
    assert by_row[32].amount == Decimal("3.29")


def test_unclassified_rows_raise_human_review_cases(tmp_path: Path) -> None:
    bank_csv = tmp_path / "bank.csv"
    bank_csv.write_text(
        "date,description,reference,amount,currency\n"
        "2026-11-17,AMAZON SETTLEMENT 23871459021,,298.94,INR\n",
        encoding="utf-8",
    )
    bundle = execute_reconciliation(
        workspace_path=tmp_path / "ws.db",
        period_id="unclassified-check",
        settlement_csv=FIXTURE_INR_TSV,
        bank_csv=bank_csv,
        as_of_date=date(2026, 11, 18),
    )
    unclassified_cases = [
        c for c in bundle.cases if c.classification == ExceptionClassification.UNCLASSIFIED
    ]
    # Expected 1 unclassified row in the INR sample: row 32 (Order/ItemPrice/Tax +3.29).
    assert len(unclassified_cases) == 1
    assert unclassified_cases[0].evidence_links[0].source_row_number == 32
    assert bundle.summary.total_expected_settlement == Decimal("298.94")
    assert bundle.summary.unexplained_variance == Decimal("0.00")


def test_bank_tsv_and_csv_produce_identical_events(tmp_path: Path) -> None:
    from payoutos.ingestion.adapters.bank_csv import parse_bank_csv

    rows = (
        "date\tdescription\treference\tamount\tcurrency\n"
        "2026-11-17\tAMAZON SETTLEMENT 23871459021\tUTR-123\t298.94\tINR\n"
    )
    tsv_path = tmp_path / "bank.tsv"
    csv_path = tmp_path / "bank.csv"
    tsv_path.write_text(rows, encoding="utf-8")
    csv_path.write_text(_tsv_to_csv_text(rows), encoding="utf-8")

    tsv_res = parse_bank_csv(tsv_path, file_id="f_tsv", run_id="r_test")
    csv_res = parse_bank_csv(csv_path, file_id="f_csv", run_id="r_test")

    assert len(tsv_res.errors) == 0
    assert len(tsv_res.events) == 1
    assert tsv_res.events[0].event_id == csv_res.events[0].event_id
    assert tsv_res.events[0].amount == csv_res.events[0].amount
    assert tsv_res.events[0].external_reference == csv_res.events[0].external_reference

"""Seeded synthetic Amazon India dataset generator with planted edge cases.

All generated CSVs are strictly synthetic illustrative fixtures — they are NOT
real seller exports or verified production Amazon Seller Central reports.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

SETTLEMENT_HEADERS = [
    "settlement-id",
    "settlement-start-date",
    "settlement-end-date",
    "deposit-date",
    "total-amount",
    "currency",
    "transaction-type",
    "order-id",
    "transaction-id",
    "external-reference",
    "amount-type",
    "amount-description",
    "amount",
    "posted-date",
]

ORDER_HEADERS = [
    "amazon-order-id",
    "purchase-date",
    "order-status",
    "item-price",
    "currency",
    "fulfillment-channel",
]

BANK_HEADERS = [
    "date",
    "description",
    "reference",
    "amount",
    "currency",
]


@dataclass(frozen=True)
class SyntheticDatasetPaths:
    """Paths created by generate_synthetic_amazon_in_dataset."""

    settlement_csv: Path
    orders_csv: Path
    bank_csv: Path
    ground_truth_json: Path


def _srow(
    sid: str,
    s_start: str,
    s_end: str,
    dep: str,
    total: str,
    tx_type: str,
    oid: str,
    txid: str,
    ref: str,
    atype: str,
    desc: str,
    amt: str,
    posted: str,
) -> dict[str, str]:
    return {
        "settlement-id": sid,
        "settlement-start-date": s_start,
        "settlement-end-date": s_end,
        "deposit-date": dep,
        "total-amount": total,
        "currency": "INR",
        "transaction-type": tx_type,
        "order-id": oid,
        "transaction-id": txid,
        "external-reference": ref,
        "amount-type": atype,
        "amount-description": desc,
        "amount": amt,
        "posted-date": posted,
    }


def generate_synthetic_amazon_in_dataset(out_dir: Path) -> SyntheticDatasetPaths:
    """Generate realistic synthetic Amazon India CSVs and ground_truth.json.

    Planted scenarios:
      1. SET-1001: Exact external ref match (Stage 1) -> INR 8500.00
      2. SET-1002: Settlement ID in bank narration match (Stage 2) -> INR 4200.00
      3. SET-1003: Exact amount with 3-day payout lag (Stage 4) -> INR 6300.00
      4. SET-1004 + SET-1005: Combined bank deposit (Stage 5, N:1) -> INR 3100 + 2900 = 6000.00
      5. SET-1006: Split bank payout across 2 deposits (Stage 5, 1:N) -> INR 5000 = 2000 + 3000
      6. SET-1007 + SET-1008: Ambiguous identical amounts on same day (MUST NOT auto-match)
      7. SET-1009: Reserve withheld (-1500.00) + fee discrepancy (>20% cap) + duplicate row
      8. SET-1010: Timing cutoff awaiting deposit (within payout window)
      9. SET-1011: Cross-period refund (order not in orders CSV) + reserve release (+1500.00)
     10. Malformed row in settlement CSV (bad amount) for graceful error handling
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    settlement_rows: list[dict[str, str]] = [
        # 1. Stage 1: Exact external ref UTR1001 (net 8500.00)
        _srow("SET-1001", "2026-12-01", "2026-12-03", "2026-12-04", "8500.00", "Order",
              "402-1000001-0000001", "TXN-1001-A", "UTR1001", "ItemPrice", "Principal",
              "10000.00", "2026-12-02"),
        _srow("SET-1001", "2026-12-01", "2026-12-03", "2026-12-04", "8500.00", "Order",
              "402-1000001-0000001", "TXN-1001-B", "UTR1001", "ItemFees", "Referral Fee",
              "-1000.00", "2026-12-02"),
        _srow("SET-1001", "2026-12-01", "2026-12-03", "2026-12-04", "8500.00", "Order",
              "402-1000001-0000001", "TXN-1001-C", "UTR1001", "ItemFees", "FBA Weight Handling",
              "-500.00", "2026-12-02"),
        # 2. Stage 2: Settlement ID in bank narration (net 4200.00)
        _srow("SET-1002", "2026-12-02", "2026-12-04", "2026-12-06", "4200.00", "Order",
              "402-1000002-0000002", "TXN-1002-A", "", "ItemPrice", "Principal",
              "5000.00", "2026-12-03"),
        _srow("SET-1002", "2026-12-02", "2026-12-04", "2026-12-06", "4200.00", "Order",
              "402-1000002-0000002", "TXN-1002-B", "", "ItemFees", "Commission",
              "-800.00", "2026-12-03"),
        # 3. Stage 4: Amount + 3-day payout lag (net 6300.00)
        _srow("SET-1003", "2026-12-03", "2026-12-05", "2026-12-08", "6300.00", "Order",
              "402-1000003-0000003", "TXN-1003-A", "", "ItemPrice", "Principal",
              "7000.00", "2026-12-04"),
        _srow("SET-1003", "2026-12-03", "2026-12-05", "2026-12-08", "6300.00", "Order",
              "402-1000003-0000003", "TXN-1003-B", "", "ItemFees", "Referral Fee",
              "-700.00", "2026-12-04"),
        # 4. Stage 5 N:1 Combined deposit (3100 + 2900 = 6000.00)
        _srow("SET-1004", "2026-12-05", "2026-12-06", "2026-12-09", "3100.00", "Order",
              "402-1000004-0000004", "TXN-1004-A", "", "ItemPrice", "Principal",
              "3100.00", "2026-12-06"),
        _srow("SET-1005", "2026-12-05", "2026-12-06", "2026-12-09", "2900.00", "Order",
              "402-1000005-0000005", "TXN-1005-A", "", "ItemPrice", "Principal",
              "2900.00", "2026-12-06"),
        # 5. Stage 5 1:N Split payout (5000.00 = 2000 + 3000)
        _srow("SET-1006", "2026-12-07", "2026-12-08", "2026-12-10", "5000.00", "Order",
              "402-1000006-0000006", "TXN-1006-A", "", "ItemPrice", "Principal",
              "5000.00", "2026-12-08"),
        # 6. Ambiguous duplicate amounts on same day (MUST remain unmatched!)
        _srow("SET-1007", "2026-12-09", "2026-12-10", "2026-12-13", "1111.00", "Order",
              "402-1000007-0000007", "TXN-1007-A", "", "ItemPrice", "Principal",
              "1111.00", "2026-12-10"),
        _srow("SET-1008", "2026-12-09", "2026-12-10", "2026-12-13", "1111.00", "Order",
              "402-1000008-0000008", "TXN-1008-A", "", "ItemPrice", "Principal",
              "1111.00", "2026-12-10"),
        # 7. Reserve withheld + fee discrepancy (>20% cap) + duplicate row
        _srow("SET-1009", "2026-12-01", "2026-12-05", "2026-12-07", "1650.00", "Order",
              "402-1000009-0000009", "TXN-1009-A", "UTR1009", "ItemPrice", "Principal",
              "10000.00", "2026-12-04"),
        _srow("SET-1009", "2026-12-01", "2026-12-05", "2026-12-07", "1650.00", "Order",
              "402-1000009-0000009", "TXN-1009-B", "UTR1009", "ItemFees", "Referral Fee",
              "-6850.00", "2026-12-04"),
        # Exact duplicate of TXN-1009-B (must be skipped by idempotency key)
        _srow("SET-1009", "2026-12-01", "2026-12-05", "2026-12-07", "1650.00", "Order",
              "402-1000009-0000009", "TXN-1009-B", "UTR1009", "ItemFees", "Referral Fee",
              "-6850.00", "2026-12-04"),
        _srow("SET-1009", "2026-12-01", "2026-12-05", "2026-12-07", "1650.00", "Reserve",
              "", "TXN-1009-R", "UTR1009", "Reserve", "Account Level Reserve Withheld",
              "-1500.00", "2026-12-05"),
        # 8. Timing cutoff (awaiting bank deposit within 5-day lag)
        _srow("SET-1010", "2026-12-12", "2026-12-14", "2026-12-17", "2450.00", "Order",
              "402-1000010-0000010", "TXN-1010-A", "", "ItemPrice", "Principal",
              "2450.00", "2026-12-13"),
        # 9. Cross-period refund + reserve release (matched via UTR1011)
        _srow("SET-1011", "2026-12-10", "2026-12-12", "2026-12-13", "900.00", "Refund",
              "402-0999999-PRIOR01", "TXN-1011-A", "UTR1011", "ItemPrice", "Refund Principal",
              "-600.00", "2026-12-11"),
        _srow("SET-1011", "2026-12-10", "2026-12-12", "2026-12-13", "900.00", "Reserve",
              "", "TXN-1011-B", "UTR1011", "Reserve", "Account Level Reserve Released",
              "1500.00", "2026-12-12"),
        # 10. Malformed row (non-numeric amount)
        _srow("SET-1001", "2026-12-01", "2026-12-03", "2026-12-04", "8500.00", "Order",
              "402-BADROW-0000000", "TXN-BAD-1", "", "ItemPrice", "Malformed sample row",
              "NOT_A_NUMBER", "2026-12-02"),
    ]

    order_rows = [
        {"amazon-order-id": "402-1000001-0000001", "purchase-date": "2026-12-01",
         "order-status": "Shipped", "item-price": "10000.00", "currency": "INR",
         "fulfillment-channel": "AFN"},
        {"amazon-order-id": "402-1000002-0000002", "purchase-date": "2026-12-02",
         "order-status": "Shipped", "item-price": "5000.00", "currency": "INR",
         "fulfillment-channel": "MFN"},
        {"amazon-order-id": "402-1000003-0000003", "purchase-date": "2026-12-03",
         "order-status": "Shipped", "item-price": "7000.00", "currency": "INR",
         "fulfillment-channel": "AFN"},
        {"amazon-order-id": "402-1000009-0000009", "purchase-date": "2026-12-02",
         "order-status": "Shipped", "item-price": "10000.00", "currency": "INR",
         "fulfillment-channel": "AFN"},
    ]

    bank_rows = [
        {"date": "2026-12-04", "description": "NEFT AMAZON PAYOUT", "reference": "UTR1001",
         "amount": "8500.00", "currency": "INR"},
        {"date": "2026-12-06", "description": "AMAZON SELLER PAYOUT SET-1002", "reference": "",
         "amount": "4200.00", "currency": "INR"},
        {"date": "2026-12-08", "description": "NEFT AMAZON INDIA", "reference": "",
         "amount": "6300.00", "currency": "INR"},
        {"date": "2026-12-09", "description": "NEFT AMAZON COMBINED", "reference": "",
         "amount": "6000.00", "currency": "INR"},
        {"date": "2026-12-10", "description": "NEFT AMAZON PART A", "reference": "",
         "amount": "2000.00", "currency": "INR"},
        {"date": "2026-12-10", "description": "NEFT AMAZON PART B", "reference": "",
         "amount": "3000.00", "currency": "INR"},
        {"date": "2026-12-13", "description": "NEFT AMAZON AMBIGUOUS 1", "reference": "",
         "amount": "1111.00", "currency": "INR"},
        {"date": "2026-12-13", "description": "NEFT AMAZON AMBIGUOUS 2", "reference": "",
         "amount": "1111.00", "currency": "INR"},
        {"date": "2026-12-07", "description": "NEFT AMAZON PAYOUT", "reference": "UTR1009",
         "amount": "1650.00", "currency": "INR"},
        {"date": "2026-12-13", "description": "NEFT AMAZON PAYOUT", "reference": "UTR1011",
         "amount": "900.00", "currency": "INR"},
    ]

    settlement_csv = out_dir / "amazon_settlement.csv"
    orders_csv = out_dir / "amazon_orders.csv"
    bank_csv = out_dir / "bank_statement.csv"
    ground_truth_json = out_dir / "ground_truth.json"

    for path, headers, rows in (
        (settlement_csv, SETTLEMENT_HEADERS, settlement_rows),
        (orders_csv, ORDER_HEADERS, order_rows),
        (bank_csv, BANK_HEADERS, bank_rows),
    ):
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

    ground_truth = {
        "synthetic": True,
        "note": "Illustrative synthetic Amazon India fixture — not real production data.",
        "expected_matched_settlement_ids": [
            "SET-1001",
            "SET-1002",
            "SET-1003",
            "SET-1004",
            "SET-1005",
            "SET-1006",
            "SET-1009",
            "SET-1011",
        ],
        "expected_ambiguous_settlement_ids": ["SET-1007", "SET-1008"],
        "expected_timing_difference_settlement_ids": ["SET-1010"],
        "expected_duplicate_rows": 1,
        "expected_import_errors": 1,
        "expected_total_settlement": str(
            Decimal("8500.00")
            + Decimal("4200.00")
            + Decimal("6300.00")
            + Decimal("3100.00")
            + Decimal("2900.00")
            + Decimal("5000.00")
            + Decimal("1111.00")
            + Decimal("1111.00")
            + Decimal("1650.00")
            + Decimal("2450.00")
            + Decimal("900.00")
        ),
        "expected_fee_discrepancy_order_id": "402-1000009-0000009",
        "expected_cross_period_refund_order_id": "402-0999999-PRIOR01",
    }
    ground_truth_json.write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")

    return SyntheticDatasetPaths(
        settlement_csv=settlement_csv,
        orders_csv=orders_csv,
        bank_csv=bank_csv,
        ground_truth_json=ground_truth_json,
    )

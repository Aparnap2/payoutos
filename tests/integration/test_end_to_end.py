"""End-to-end integration tests covering synthetic fixtures, idempotency, XSS, and CLI."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from typer.testing import CliRunner

from payoutos.cli import app
from payoutos.engine.service import execute_reconciliation
from payoutos.models import ExceptionClassification
from payoutos.reporting.renderer import write_reconciliation_reports
from payoutos.synthetic.amazon_in_generator import generate_synthetic_amazon_in_dataset

runner = CliRunner()


def test_end_to_end_synthetic_matches_ground_truth_and_is_idempotent(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    out_dir = tmp_path / "reports"
    db_path = tmp_path / "workspace.db"

    paths = generate_synthetic_amazon_in_dataset(data_dir)
    gt = json.loads(paths.ground_truth_json.read_text(encoding="utf-8"))

    bundle1 = execute_reconciliation(
        workspace_path=db_path,
        period_id="2026-12-demo",
        settlement_csv=paths.settlement_csv,
        orders_csv=paths.orders_csv,
        bank_csv=paths.bank_csv,
        as_of_date=__import__("datetime").date(2026, 12, 16),
    )

    assert bundle1.summary.invariants_passed is True
    assert bundle1.summary.duplicate_rows_detected == gt["expected_duplicate_rows"]
    assert bundle1.summary.import_errors_count == gt["expected_import_errors"]
    assert bundle1.summary.total_expected_settlement == Decimal(gt["expected_total_settlement"])

    # Every exception must point to at least one source evidence reference.
    assert all(len(c.evidence_links) >= 1 for c in bundle1.cases)

    classifications = {c.classification for c in bundle1.cases}
    assert ExceptionClassification.BANK_MISMATCH in classifications
    assert ExceptionClassification.TIMING_DIFFERENCE in classifications
    assert ExceptionClassification.DUPLICATE_EVENT in classifications
    assert ExceptionClassification.FEE_DISCREPANCY in classifications
    assert ExceptionClassification.RESERVE_WITHHELD in classifications
    assert ExceptionClassification.REFUND_ADJUSTMENT in classifications

    report_paths = write_reconciliation_reports(bundle1, out_dir)
    assert report_paths["markdown"].exists()
    assert report_paths["html"].exists()
    assert report_paths["json"].exists()
    assert report_paths["csv"].exists()

    # Re-run on identical inputs: zero silent duplicates added.
    bundle2 = execute_reconciliation(
        workspace_path=db_path,
        period_id="2026-12-demo",
        settlement_csv=paths.settlement_csv,
        orders_csv=paths.orders_csv,
        bank_csv=paths.bank_csv,
        as_of_date=__import__("datetime").date(2026, 12, 16),
    )
    assert bundle2.summary.duplicate_files_skipped == 3
    assert bundle2.summary.imported_events_count == bundle1.summary.imported_events_count
    assert bundle2.summary.total_expected_settlement == bundle1.summary.total_expected_settlement


def test_html_report_escapes_untrusted_csv_description(tmp_path: Path) -> None:
    s_csv = tmp_path / "s.csv"
    b_csv = tmp_path / "b.csv"
    s_csv.write_text(
        "settlement-id,posted-date,amount,currency,amount-description\n"
        'SET-XSS,2026-12-01,100.00,INR,"<script>alert(1)</script>"\n',
        encoding="utf-8",
    )
    b_csv.write_text(
        "date,description,reference,amount,currency\n"
        "2026-12-03,<script>alert(1)</script>,,99.00,INR\n",
        encoding="utf-8",
    )
    bundle = execute_reconciliation(
        workspace_path=tmp_path / "xss.db",
        period_id="xss-test",
        settlement_csv=s_csv,
        bank_csv=b_csv,
    )
    paths = write_reconciliation_reports(bundle, tmp_path / "out")
    html = paths["html"].read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_cli_full_workflow(tmp_path: Path) -> None:
    data_dir = tmp_path / "syn"
    out_dir = tmp_path / "rep"
    db_path = tmp_path / "ws.db"

    res_gen = runner.invoke(app, ["generate-synthetic", "--out", str(data_dir)])
    assert res_gen.exit_code == 0

    res_hc = runner.invoke(
        app,
        [
            "health-check",
            "--settlement",
            str(data_dir / "amazon_settlement.csv"),
            "--orders",
            str(data_dir / "amazon_orders.csv"),
            "--bank",
            str(data_dir / "bank_statement.csv"),
            "--out",
            str(out_dir / "hc.md"),
        ],
    )
    assert res_hc.exit_code == 0
    assert (out_dir / "hc.md").exists()

    res_rec = runner.invoke(
        app,
        [
            "reconcile",
            "--settlement",
            str(data_dir / "amazon_settlement.csv"),
            "--orders",
            str(data_dir / "amazon_orders.csv"),
            "--bank",
            str(data_dir / "bank_statement.csv"),
            "--output",
            str(out_dir),
            "--workspace",
            str(db_path),
            "--period",
            "cli-demo",
            "--as-of",
            "2026-12-16",
        ],
    )
    assert res_rec.exit_code == 0
    assert "Unexplained:" in res_rec.stdout

    res_list = runner.invoke(app, ["cases", "list", "--workspace", str(db_path)])
    assert res_list.exit_code == 0
    assert "CASE-" in res_list.stdout
    first_case_id = res_list.stdout.splitlines()[0].split("|", 1)[0].strip()

    res_dec = runner.invoke(
        app,
        [
            "cases",
            "decide",
            "--workspace",
            str(db_path),
            "--case-id",
            first_case_id,
            "--to-state",
            "explained_legitimate",
            "--reviewer",
            "tester",
            "--reason",
            "Verified",
            "--evidence-note",
            "Checked bank CSV",
        ],
    )
    assert res_dec.exit_code == 0

    res_sum = runner.invoke(app, ["summary", "--workspace", str(db_path)])
    assert res_sum.exit_code == 0
    assert "cli-demo" in res_sum.stdout

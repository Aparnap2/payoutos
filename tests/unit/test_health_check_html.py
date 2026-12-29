"""Tests for owner-friendly HTML rendering of the Marketplace Settlement Health Check."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from typer.testing import CliRunner

from payoutos.cli import app
from payoutos.models import HealthCheckDimension, HealthCheckReport
from payoutos.reporting.renderer import render_health_check_html

runner = CliRunner()


def test_render_health_check_html_escapes_untrusted_text() -> None:
    report = HealthCheckReport(
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 14),
        bank_end=date(2026, 12, 16),
        files_analysed=("<script>alert(1)</script>.csv",),
        total_score=74,
        readiness_band="Usable, with minor data gaps noted",
        dimensions=(
            HealthCheckDimension(
                name="Schema completeness", score=25, max_score=25, detail="6/6 columns"
            ),
        ),
        warnings=("<b>bad row</b>",),
        gross_settlement_credits=Decimal("100.00"),
        refunds_and_reversals=Decimal("0.00"),
        fees_shipping_adjustments=Decimal("-10.00"),
        net_reserve_movement=Decimal("0.00"),
        expected_net_payout=Decimal("90.00"),
        matched_bank_deposits=Decimal("90.00"),
        unmatched_bank_deposits_count=0,
        unexplained_variance=Decimal("0.00"),
        duplicate_events_count=0,
        recommended_next_steps=("No action needed.",),
    )
    html = render_health_check_html(report)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "74 / 100" in html
    assert "INR 90.00" in html


def test_cli_health_check_writes_html_when_extension_is_html(tmp_path: Path) -> None:
    data_dir = tmp_path / "syn"
    out_html = tmp_path / "health_check.html"
    assert runner.invoke(app, ["generate-synthetic", "--out", str(data_dir)]).exit_code == 0

    res = runner.invoke(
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
            str(out_html),
        ],
    )
    assert res.exit_code == 0
    html = out_html.read_text(encoding="utf-8")
    assert "<!doctype html>" in html.lower()
    assert "Marketplace Settlement Health Check" in html
    assert "Data-Quality Score Breakdown" in html

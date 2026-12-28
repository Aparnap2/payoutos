"""Safe Markdown, HTML (autoescaped), JSON, and CSV report generators."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from jinja2 import Environment, select_autoescape

from payoutos.engine.service import ReconciliationBundle
from payoutos.models import HealthCheckReport

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>PayoutOS Reconciliation Report — {{ summary.period_id }}</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #111827; line-height: 1.5; }
    h1, h2 { color: #0f172a; }
    .notice { background: #fef3c7; border-left: 4px solid #d97706; padding: 0.75rem 1rem; margin: 1rem 0; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1rem; margin: 1rem 0; }
    .card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 1rem; background: #f9fafb; }
    .label { font-size: 0.85rem; color: #4b5563; }
    .value { font-size: 1.25rem; font-weight: 700; margin-top: 0.25rem; }
    table { width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: 0.9rem; }
    th, td { border: 1px solid #e5e7eb; padding: 0.5rem 0.65rem; text-align: left; vertical-align: top; }
    th { background: #f3f4f6; }
    .badge { display: inline-block; padding: 0.15rem 0.45rem; border-radius: 4px; background: #e0e7ff; font-size: 0.8rem; }
  </style>
</head>
<body>
  <h1>PayoutOS Reconciliation Report</h1>
  <p><strong>Period:</strong> {{ summary.period_id }} &middot; <strong>Run ID:</strong> {{ summary.run_id }} &middot; <strong>Rules:</strong> {{ summary.rule_version }}</p>

  <div class="notice">
    <strong>Important scope notice:</strong> This report is an investigation aid, not accounting, audit, or tax advice.
    An unexplained variance or possible discrepancy does <em>not</em> indicate money owed, lost cash, or guaranteed recovery without human verification against original source records.
  </div>

  <h2>Reconciliation Summary (INR)</h2>
  <div class="grid">
    <div class="card"><div class="label">Imported Events</div><div class="value">{{ summary.imported_events_count }}</div></div>
    <div class="card"><div class="label">Expected Settlement</div><div class="value">INR {{ summary.total_expected_settlement }}</div></div>
    <div class="card"><div class="label">Bank Deposits</div><div class="value">INR {{ summary.total_bank_deposits }}</div></div>
    <div class="card"><div class="label">Matched Amount</div><div class="value">INR {{ summary.total_matched_amount }}</div></div>
    <div class="card"><div class="label">Unexplained Variance</div><div class="value">INR {{ summary.unexplained_variance }}</div></div>
    <div class="card"><div class="label">Open Cases / Exceptions</div><div class="value">{{ summary.exceptions_count }}</div></div>
    <div class="card"><div class="label">Duplicates Detected</div><div class="value">{{ summary.duplicate_rows_detected }}</div></div>
    <div class="card"><div class="label">Import Warnings</div><div class="value">{{ summary.import_errors_count }}</div></div>
  </div>

  <p><strong>Financial invariants passed:</strong> {{ "Yes" if summary.invariants_passed else "No — see warnings below" }}</p>
  {% if summary.invariant_warnings %}
  <ul>{% for w in summary.invariant_warnings %}<li>{{ w }}</li>{% endfor %}</ul>
  {% endif %}

  <h2>Matched Settlement Payouts ({{ matches | length }})</h2>
  <table>
    <thead>
      <tr><th>Match ID</th><th>Stage</th><th>Confidence</th><th>Expected (INR)</th><th>Matched (INR)</th><th>Date Var (d)</th><th>Evidence</th></tr>
    </thead>
    <tbody>
      {% for m in matches %}
      <tr>
        <td>{{ m.match_id }}</td>
        <td><span class="badge">{{ m.stage.value }}</span></td>
        <td>{{ m.confidence.value }}</td>
        <td>{{ m.expected_amount }}</td>
        <td>{{ m.matched_amount }}</td>
        <td>{{ m.date_variance_days }}</td>
        <td>{{ m.evidence_summary }}</td>
      </tr>
      {% endfor %}
    </tbody>
  </table>

  <h2>Exception &amp; Investigation Register ({{ cases | length }})</h2>
  <table>
    <thead>
      <tr><th>Case ID</th><th>Classification</th><th>Amount (INR)</th><th>Date</th><th>Status</th><th>Evidence Refs</th><th>Explanation &amp; Uncertainty</th><th>Recommended Next Step</th></tr>
    </thead>
    <tbody>
      {% for c in cases %}
      <tr>
        <td>{{ c.case_id }}</td>
        <td><span class="badge">{{ c.classification.value }}</span></td>
        <td>{{ c.amount_at_issue }}</td>
        <td>{{ c.event_date.isoformat() }}</td>
        <td>{{ c.state.value }}</td>
        <td>{% for l in c.evidence_links %}{{ l.original_filename }}:{{ l.source_row_number }}{% if not loop.last %}, {% endif %}{% endfor %}</td>
        <td><strong>{{ c.title }}</strong><br>{{ c.explanation }}<br><em>{{ c.uncertainty_note }}</em></td>
        <td>{{ c.recommended_next_step }}</td>
      </tr>
      {% endfor %}
    </tbody>
  </table>

  {% if import_errors %}
  <h2>Import Errors ({{ import_errors | length }})</h2>
  <table>
    <thead><tr><th>File</th><th>Row</th><th>Code</th><th>Message</th></tr></thead>
    <tbody>
      {% for e in import_errors %}
      <tr><td>{{ e.original_filename }}</td><td>{{ e.source_row_number }}</td><td>{{ e.error_code }}</td><td>{{ e.message }}</td></tr>
      {% endfor %}
    </tbody>
  </table>
  {% endif %}
</body>
</html>
"""


def render_markdown_report(bundle: ReconciliationBundle) -> str:
    """Render reconciliation bundle into a clear Markdown owner & operator report."""
    s = bundle.summary
    lines = [
        f"# PayoutOS Reconciliation Report — {s.period_id}",
        "",
        f"- **Run ID:** `{s.run_id}`",
        f"- **Rule version:** `{s.rule_version}`",
        f"- **Invariants passed:** `{'Yes' if s.invariants_passed else 'No'}`",
        "",
        "> **Scope notice:** This report is an investigation aid, not accounting, audit, or "
        "tax advice. Unexplained variances and possible discrepancies require human verification "
        "against source records and are not claims of money owed or guaranteed recovery.",
        "",
        "## Reconciliation Summary",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Imported events | {s.imported_events_count} |",
        f"| Expected settlement total | INR {s.total_expected_settlement} |",
        f"| Bank deposits total | INR {s.total_bank_deposits} |",
        f"| Matched payout amount | INR {s.total_matched_amount} |",
        f"| Unmatched settlement amount | INR {s.total_unmatched_settlement_amount} |",
        f"| Unmatched bank amount | INR {s.total_unmatched_bank_amount} |",
        f"| Unexplained variance | INR {s.unexplained_variance} |",
        f"| Matches count | {s.matches_count} |",
        f"| Exceptions / cases | {s.exceptions_count} |",
        f"| Duplicate files skipped | {s.duplicate_files_skipped} |",
        f"| Duplicate rows detected | {s.duplicate_rows_detected} |",
        f"| Malformed row errors | {s.import_errors_count} |",
        "",
    ]

    if s.invariant_warnings:
        lines.extend(["### Invariant Warnings", ""])
        for w in s.invariant_warnings:
            lines.append(f"- {w}")
        lines.append("")

    lines.extend([f"## Matched Payouts ({len(bundle.matches)})", ""])
    if bundle.matches:
        lines.extend(
            [
                "| Match ID | Stage | Confidence | Expected | Matched | Evidence |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for m in bundle.matches:
            lines.append(
                f"| `{m.match_id}` | `{m.stage.value}` | `{m.confidence.value}` "
                f"| INR {m.expected_amount} | INR {m.matched_amount} | {m.evidence_summary} |"
            )
    else:
        lines.append("_No payout matches recorded._")
    lines.append("")

    lines.extend([f"## Exception & Investigation Register ({len(bundle.cases)})", ""])
    if bundle.cases:
        lines.extend(
            [
                "| Case ID | Classification | Amount | Date | Status | Evidence Refs | Next Step |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for c in bundle.cases:
            refs = ", ".join(
                f"{lk.original_filename}:{lk.source_row_number}" for lk in c.evidence_links[:4]
            )
            if len(c.evidence_links) > 4:
                refs += f" (+{len(c.evidence_links) - 4} more)"
            lines.append(
                f"| `{c.case_id}` | `{c.classification.value}` | INR {c.amount_at_issue} "
                f"| {c.event_date.isoformat()} | `{c.state.value}` | `{refs}` "
                f"| {c.recommended_next_step} |"
            )
    else:
        lines.append("_No exceptions generated._")
    lines.append("")

    if bundle.import_errors:
        lines.extend([f"## Import Warnings / Malformed Rows ({len(bundle.import_errors)})", ""])
        for err in bundle.import_errors:
            lines.append(
                f"- `{err.original_filename}:{err.source_row_number}` "
                f"[{err.error_code}] {err.message}"
            )
        lines.append("")

    return "\n".join(lines)


CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_csv_cell(value: str) -> str:
    """Neutralize spreadsheet formula injection (CWE-1236) in exported text cells."""
    if value and value.startswith(CSV_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def write_reconciliation_reports(bundle: ReconciliationBundle, out_dir: Path) -> dict[str, Path]:
    """Write Markdown, autoescaped HTML, JSON, and CSV exception register to out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "reconciliation_report.md"
    html_path = out_dir / "reconciliation_report.html"
    json_path = out_dir / "reconciliation_summary.json"
    csv_path = out_dir / "exception_register.csv"

    md_path.write_text(render_markdown_report(bundle), encoding="utf-8")

    env = Environment(autoescape=select_autoescape(["html", "xml"]))
    template = env.from_string(HTML_TEMPLATE)
    html_path.write_text(
        template.render(
            summary=bundle.summary,
            matches=bundle.matches,
            cases=bundle.cases,
            import_errors=bundle.import_errors,
        ),
        encoding="utf-8",
    )

    json_path.write_text(
        json.dumps(
            {
                "summary": bundle.summary.model_dump(mode="json"),
                "matches": [m.model_dump(mode="json") for m in bundle.matches],
                "relationship_links": [
                    r.model_dump(mode="json") for r in bundle.relationship_links
                ],
                "cases": [c.model_dump(mode="json") for c in bundle.cases],
                "import_errors": [e.model_dump(mode="json") for e in bundle.import_errors],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "case_id",
                "classification",
                "state",
                "amount_at_issue",
                "currency",
                "event_date",
                "age_days",
                "priority_score",
                "title",
                "explanation",
                "uncertainty_note",
                "recommended_next_step",
                "evidence_refs",
            ],
        )
        writer.writeheader()
        for c in bundle.cases:
            writer.writerow(
                {
                    "case_id": _safe_csv_cell(c.case_id),
                    "classification": _safe_csv_cell(c.classification.value),
                    "state": _safe_csv_cell(c.state.value),
                    "amount_at_issue": str(c.amount_at_issue),
                    "currency": _safe_csv_cell(c.currency),
                    "event_date": c.event_date.isoformat(),
                    "age_days": c.age_days,
                    "priority_score": str(c.priority_score),
                    "title": _safe_csv_cell(c.title),
                    "explanation": _safe_csv_cell(c.explanation),
                    "uncertainty_note": _safe_csv_cell(c.uncertainty_note),
                    "recommended_next_step": _safe_csv_cell(c.recommended_next_step),
                    "evidence_refs": _safe_csv_cell(
                        "; ".join(
                            f"{lk.original_filename}:{lk.source_row_number}"
                            for lk in c.evidence_links
                        )
                    ),
                }
            )

    return {
        "markdown": md_path,
        "html": html_path,
        "json": json_path,
        "csv": csv_path,
    }


def render_health_check_markdown(report: HealthCheckReport) -> str:
    """Render HealthCheckReport as a readable Markdown diagnostic."""
    lines = [
        "# PayoutOS — Marketplace Settlement Health Check",
        "",
        f"- **Platform:** {report.platform}",
        f"- **Files analysed:** {', '.join(report.files_analysed)}",
        f"- **Period:** {report.period_start} to {report.period_end} (Bank end: {report.bank_end})",
        f"- **Data-Quality Score:** **{report.total_score} / 100** — {report.readiness_band}",
        "",
        "## Score Breakdown",
        "",
        "| Dimension | Score | Detail |",
        "| :--- | :--- | :--- |",
    ]
    for d in report.dimensions:
        lines.append(f"| {d.name} | {d.score} / {d.max_score} | {d.detail} |")
    lines.extend(
        [
            "",
            "## Financial Snapshot (INR)",
            "",
            f"- Gross settlement credits: INR {report.gross_settlement_credits}",
            f"- Refunds & reversals: INR {report.refunds_and_reversals}",
            f"- Fees, shipping & adjustments: INR {report.fees_shipping_adjustments}",
            f"- Net reserve movement: INR {report.net_reserve_movement}",
            f"- Expected net payout: INR {report.expected_net_payout}",
            f"- Matched bank deposits: INR {report.matched_bank_deposits}",
            f"- Unexplained variance: **INR {report.unexplained_variance}**",
            "",
            "> Unexplained variance is not classified as recoverable money or money owed "
            "until verified with source evidence and human review.",
            "",
        ]
    )
    if report.warnings:
        lines.extend(["## Data Warnings", ""])
        for w in report.warnings:
            lines.append(f"- {w}")
        lines.append("")
    lines.extend(["## Recommended Next Steps", ""])
    for step in report.recommended_next_steps:
        lines.append(f"- {step}")
    lines.append("")
    return "\n".join(lines)

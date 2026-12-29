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
    :root { --bg: #f8fafc; --surface: #ffffff; --ink: #0f172a; --muted: #475569; --border: #e2e8f0; --emerald: #059669; --emerald-bg: #ecfdf5; --amber: #b45309; --amber-bg: #fffbeb; --indigo: #3730a3; --indigo-bg: #eef2ff; }
    * { box-sizing: border-box; }
    body { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; margin: 0; background: var(--bg); color: var(--ink); line-height: 1.5; }
    .container { max-width: 1180px; margin: 0 auto; padding: 2rem 1.5rem 3rem; }
    .header { background: linear-gradient(135deg, #0b1120, #132238); color: #f8fafc; border-radius: 14px; padding: 1.5rem 1.75rem; margin-bottom: 1.25rem; display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; }
    .header h1 { margin: 0; font-size: 1.65rem; letter-spacing: -0.02em; }
    .header p { margin: 0.3rem 0 0; color: #94a3b8; font-size: 0.9rem; }
    .pill-ok { background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.35); border-radius: 999px; padding: 0.3rem 0.75rem; font-size: 0.8rem; font-weight: 600; }
    .pill-warn { background: rgba(245,158,11,0.18); color: #fcd34d; border: 1px solid rgba(245,158,11,0.35); border-radius: 999px; padding: 0.3rem 0.75rem; font-size: 0.8rem; font-weight: 600; }
    .notice { background: var(--amber-bg); border: 1px solid #fde68a; border-left: 4px solid #d97706; border-radius: 8px; padding: 0.85rem 1rem; margin: 1rem 0 1.5rem; font-size: 0.9rem; color: #78350f; }
    .plain-summary { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1.25rem; font-size: 0.95rem; }
    .plain-summary strong { color: var(--ink); }
    h2 { font-size: 1.15rem; margin: 1.75rem 0 0.75rem; color: var(--ink); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.9rem; margin: 1rem 0; }
    .card { border: 1px solid var(--border); border-radius: 10px; padding: 1rem 1.1rem; background: var(--surface); }
    .card.highlight { border-color: #a7f3d0; background: var(--emerald-bg); }
    .card.attention { border-color: #fde68a; background: var(--amber-bg); }
    .label { font-size: 0.8rem; color: var(--muted); font-weight: 500; text-transform: uppercase; letter-spacing: 0.04em; }
    .value { font-size: 1.35rem; font-weight: 700; margin-top: 0.25rem; font-variant-numeric: tabular-nums; }
    .table-wrap { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
    table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
    th, td { border-bottom: 1px solid var(--border); padding: 0.65rem 0.8rem; text-align: left; vertical-align: top; }
    tr:last-child td { border-bottom: none; }
    th { background: #f1f5f9; font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
    .badge { display: inline-block; padding: 0.18rem 0.5rem; border-radius: 999px; background: var(--indigo-bg); color: var(--indigo); font-size: 0.75rem; font-weight: 600; white-space: nowrap; }
    .badge-ok { background: var(--emerald-bg); color: var(--emerald); }
    .badge-warn { background: var(--amber-bg); color: var(--amber); }
    .num { font-variant-numeric: tabular-nums; white-space: nowrap; }
    .muted { color: var(--muted); font-size: 0.82rem; }
    .footer { margin-top: 2rem; font-size: 0.8rem; color: var(--muted); text-align: center; }
    @media print { body { background: #fff; } .container { padding: 0; } }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>PayoutOS Reconciliation Report</h1>
        <p>Period: <strong>{{ summary.period_id }}</strong> &middot; Run ID: {{ summary.run_id }} &middot; Rules: {{ summary.rule_version }}</p>
      </div>
      <div>
        {% if summary.invariants_passed %}
          <span class="pill-ok">&#10003; Financial invariants passed</span>
        {% else %}
          <span class="pill-warn">&#9888; Check invariant warnings</span>
        {% endif %}
      </div>
    </div>

    <div class="plain-summary">
      <strong>Owner summary at a glance:</strong>
      Out of <strong>INR {{ summary.total_expected_settlement }}</strong> in expected marketplace settlement payouts,
      <strong>INR {{ summary.total_matched_amount }}</strong> is matched to bank deposits with source evidence.
      <strong>INR {{ summary.unexplained_variance }}</strong> remains unexplained across <strong>{{ summary.exceptions_count }}</strong> review item(s)
      (including timing cutoffs, reserves, duplicates, and any ambiguous matches).
    </div>

    <div class="notice">
      <strong>Scope notice:</strong> This report is an investigation aid, not accounting, audit, or tax advice.
      An unexplained variance or possible discrepancy does <em>not</em> indicate money owed, lost cash, or guaranteed recovery without human verification against original source records.
    </div>

    <h2>Reconciliation Summary (INR)</h2>
    <div class="grid">
      <div class="card"><div class="label">Expected Settlement</div><div class="value">INR {{ summary.total_expected_settlement }}</div></div>
      <div class="card"><div class="label">Bank Deposits</div><div class="value">INR {{ summary.total_bank_deposits }}</div></div>
      <div class="card highlight"><div class="label">Matched Amount</div><div class="value">INR {{ summary.total_matched_amount }}</div></div>
      <div class="card attention"><div class="label">Unexplained Variance</div><div class="value">INR {{ summary.unexplained_variance }}</div></div>
      <div class="card"><div class="label">Imported Events</div><div class="value">{{ summary.imported_events_count }}</div></div>
      <div class="card"><div class="label">Open Review Cases</div><div class="value">{{ summary.exceptions_count }}</div></div>
      <div class="card"><div class="label">Duplicates Skipped</div><div class="value">{{ summary.duplicate_rows_detected }}</div></div>
      <div class="card"><div class="label">Import Warnings</div><div class="value">{{ summary.import_errors_count }}</div></div>
    </div>

    {% if summary.invariant_warnings %}
    <ul>{% for w in summary.invariant_warnings %}<li>{{ w }}</li>{% endfor %}</ul>
    {% endif %}

    <h2>Matched Settlement Payouts ({{ matches | length }})</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Match ID</th><th>Method / Stage</th><th>Confidence</th><th>Expected (INR)</th><th>Matched (INR)</th><th>Lag (d)</th><th>Evidence Summary</th></tr>
        </thead>
        <tbody>
          {% for m in matches %}
          <tr>
            <td class="num">{{ m.match_id }}</td>
            <td><span class="badge badge-ok">{{ m.stage.value }}</span></td>
            <td>{{ m.confidence.value }}</td>
            <td class="num">{{ m.expected_amount }}</td>
            <td class="num">{{ m.matched_amount }}</td>
            <td class="num">{{ m.date_variance_days }}</td>
            <td>{{ m.evidence_summary }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

    <h2>Exception &amp; Investigation Register ({{ cases | length }})</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Case ID</th><th>Category</th><th>Amount (INR)</th><th>Date</th><th>Status</th><th>Source Rows</th><th>Explanation &amp; Uncertainty</th><th>Suggested Next Step</th></tr>
        </thead>
        <tbody>
          {% for c in cases %}
          <tr>
            <td class="num"><strong>{{ c.case_id }}</strong></td>
            <td><span class="badge badge-warn">{{ c.classification.value }}</span></td>
            <td class="num">{{ c.amount_at_issue }}</td>
            <td class="num">{{ c.event_date.isoformat() }}</td>
            <td><span class="badge">{{ c.state.value }}</span></td>
            <td class="muted">{% for l in c.evidence_links %}{{ l.original_filename }}:{{ l.source_row_number }}{% if not loop.last %}, {% endif %}{% endfor %}</td>
            <td><strong>{{ c.title }}</strong><br>{{ c.explanation }}<br><span class="muted"><em>{{ c.uncertainty_note }}</em></span></td>
            <td>{{ c.recommended_next_step }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

    {% if import_errors %}
    <h2>Import Warnings &amp; Malformed Rows ({{ import_errors | length }})</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>File</th><th>Row</th><th>Code</th><th>Message</th></tr></thead>
        <tbody>
          {% for e in import_errors %}
          <tr><td>{{ e.original_filename }}</td><td class="num">{{ e.source_row_number }}</td><td><span class="badge badge-warn">{{ e.error_code }}</span></td><td>{{ e.message }}</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% endif %}

    <div class="footer">Generated locally by PayoutOS ({{ summary.rule_version }}) &middot; Decimal arithmetic only &middot; Apache-2.0</div>
  </div>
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


HEALTH_CHECK_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>PayoutOS — Marketplace Settlement Health Check</title>
  <style>
    :root { --bg: #f8fafc; --surface: #ffffff; --ink: #0f172a; --muted: #475569; --border: #e2e8f0; --emerald: #059669; --emerald-bg: #ecfdf5; --amber: #b45309; --amber-bg: #fffbeb; }
    * { box-sizing: border-box; }
    body { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; margin: 0; background: var(--bg); color: var(--ink); line-height: 1.5; }
    .container { max-width: 1100px; margin: 0 auto; padding: 2rem 1.5rem 3rem; }
    .header { background: linear-gradient(135deg, #0b1120, #132238); color: #f8fafc; border-radius: 14px; padding: 1.5rem 1.75rem; margin-bottom: 1.25rem; display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; }
    .header h1 { margin: 0; font-size: 1.6rem; letter-spacing: -0.02em; }
    .header p { margin: 0.3rem 0 0; color: #94a3b8; font-size: 0.9rem; }
    .score-pill { background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.35); border-radius: 999px; padding: 0.4rem 0.95rem; font-size: 0.95rem; font-weight: 700; font-variant-numeric: tabular-nums; }
    .score-pill.warn { background: rgba(245,158,11,0.18); color: #fcd34d; border-color: rgba(245,158,11,0.35); }
    .notice { background: var(--amber-bg); border: 1px solid #fde68a; border-left: 4px solid #d97706; border-radius: 8px; padding: 0.85rem 1rem; margin: 1rem 0 1.5rem; font-size: 0.9rem; color: #78350f; }
    .plain-summary { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 1rem 1.25rem; margin-bottom: 1.25rem; font-size: 0.95rem; }
    h2 { font-size: 1.15rem; margin: 1.6rem 0 0.75rem; color: var(--ink); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.9rem; margin: 1rem 0; }
    .card { border: 1px solid var(--border); border-radius: 10px; padding: 1rem 1.1rem; background: var(--surface); }
    .card.highlight { border-color: #a7f3d0; background: var(--emerald-bg); }
    .card.attention { border-color: #fde68a; background: var(--amber-bg); }
    .label { font-size: 0.78rem; color: var(--muted); font-weight: 500; text-transform: uppercase; letter-spacing: 0.04em; }
    .value { font-size: 1.3rem; font-weight: 700; margin-top: 0.25rem; font-variant-numeric: tabular-nums; }
    .table-wrap { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
    table { width: 100%; border-collapse: collapse; font-size: 0.89rem; }
    th, td { border-bottom: 1px solid var(--border); padding: 0.7rem 0.85rem; text-align: left; vertical-align: middle; }
    tr:last-child td { border-bottom: none; }
    th { background: #f1f5f9; font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
    .bar-bg { width: 120px; height: 8px; background: #e2e8f0; border-radius: 999px; overflow: hidden; display: inline-block; vertical-align: middle; margin-right: 0.5rem; }
    .bar-fill { display: block; height: 100%; background: var(--emerald); border-radius: 999px; }
    .bar-fill.warn { background: #d97706; }
    .num { font-variant-numeric: tabular-nums; white-space: nowrap; }
    .list-box { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 0.85rem 1.25rem; }
    .list-box ul { margin: 0.25rem 0; padding-left: 1.25rem; }
    .list-box li { margin: 0.3rem 0; font-size: 0.92rem; }
    .footer { margin-top: 2rem; font-size: 0.8rem; color: var(--muted); text-align: center; }
    @media print { body { background: #fff; } .container { padding: 0; } }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>Marketplace Settlement Health Check</h1>
        <p>{{ report.platform }} &middot; Period: <strong>{{ report.period_start }} to {{ report.period_end }}</strong> (Bank ends: {{ report.bank_end }})</p>
        <p>Files: {{ report.files_analysed | join(', ') }}</p>
      </div>
      <div>
        <span class="score-pill{% if report.total_score < 85 %} warn{% endif %}">Score: {{ report.total_score }} / 100</span>
      </div>
    </div>

    <div class="plain-summary">
      <strong>Readiness verdict:</strong> {{ report.readiness_band }}.
      Expected net settlement is <strong>INR {{ report.expected_net_payout }}</strong>,
      <strong>INR {{ report.matched_bank_deposits }}</strong> matched to bank deposits, and
      <strong>INR {{ report.unexplained_variance }}</strong> remains unexplained.
    </div>

    <div class="notice">
      <strong>Scope notice:</strong> Unexplained variance is not classified as recoverable money or money owed until verified with source evidence and human review.
    </div>

    <h2>Financial Snapshot (INR)</h2>
    <div class="grid">
      <div class="card"><div class="label">Gross Settlement Credits</div><div class="value">INR {{ report.gross_settlement_credits }}</div></div>
      <div class="card"><div class="label">Refunds &amp; Reversals</div><div class="value">INR {{ report.refunds_and_reversals }}</div></div>
      <div class="card"><div class="label">Fees, Shipping &amp; Adj.</div><div class="value">INR {{ report.fees_shipping_adjustments }}</div></div>
      <div class="card"><div class="label">Net Reserve Movement</div><div class="value">INR {{ report.net_reserve_movement }}</div></div>
      <div class="card"><div class="label">Expected Net Payout</div><div class="value">INR {{ report.expected_net_payout }}</div></div>
      <div class="card highlight"><div class="label">Matched Bank Deposits</div><div class="value">INR {{ report.matched_bank_deposits }}</div></div>
      <div class="card attention"><div class="label">Unexplained Variance</div><div class="value">INR {{ report.unexplained_variance }}</div></div>
    </div>

    <h2>Data-Quality Score Breakdown</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Dimension</th><th>Score</th><th>Visual</th><th>Detail</th></tr>
        </thead>
        <tbody>
          {% for d in report.dimensions %}
          {% set pct = (d.score * 100 // d.max_score) if d.max_score else 0 %}
          <tr>
            <td><strong>{{ d.name }}</strong></td>
            <td class="num">{{ d.score }} / {{ d.max_score }}</td>
            <td><span class="bar-bg"><span class="bar-fill{% if pct < 75 %} warn{% endif %}" style="width: {{ pct }}%;"></span></span><span class="num">{{ pct }}%</span></td>
            <td>{{ d.detail }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

    {% if report.warnings %}
    <h2>Data Warnings</h2>
    <div class="list-box">
      <ul>{% for w in report.warnings %}<li>{{ w }}</li>{% endfor %}</ul>
    </div>
    {% endif %}

    <h2>Recommended Next Steps</h2>
    <div class="list-box">
      <ul>{% for step in report.recommended_next_steps %}<li>{{ step }}</li>{% endfor %}</ul>
    </div>

    <div class="footer">Generated locally by PayoutOS &middot; Read-only diagnostic &middot; Decimal arithmetic only &middot; Apache-2.0</div>
  </div>
</body>
</html>
"""


def render_health_check_html(report: HealthCheckReport) -> str:
    """Render HealthCheckReport as an autoescaped owner-friendly HTML diagnostic."""
    env = Environment(autoescape=select_autoescape(["html", "xml"]))
    template = env.from_string(HEALTH_CHECK_HTML_TEMPLATE)
    return template.render(report=report)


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

"""PayoutOS local-first command-line interface."""

from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

import typer

from payoutos.engine.health_check import compute_health_check
from payoutos.engine.service import execute_reconciliation
from payoutos.engine.state_machine import InvalidStateTransitionError, validate_case_transition
from payoutos.ingestion.adapters.amazon_in_orders import parse_amazon_in_orders
from payoutos.ingestion.adapters.amazon_in_settlement import parse_amazon_in_settlement
from payoutos.ingestion.adapters.bank_csv import parse_bank_csv
from payoutos.ingestion.parsing_utils import CsvIngestionError
from payoutos.investigation.sarvam_brief import SarvamBriefError, generate_sarvam_case_brief
from payoutos.models import CaseDecision, CaseState
from payoutos.reporting.renderer import (
    render_health_check_html,
    render_health_check_markdown,
    write_reconciliation_reports,
)
from payoutos.storage.db import connect_workspace
from payoutos.storage.repositories import (
    list_cases,
    load_case,
    load_latest_run_summary,
    record_case_decision,
)
from payoutos.synthetic.amazon_in_generator import generate_synthetic_amazon_in_dataset

app = typer.Typer(
    name="payoutos",
    help="Local-first deterministic Amazon India settlement reconciliation engine.",
    no_args_is_help=True,
)
cases_app = typer.Typer(help="Inspect and record human decisions on investigation cases.")
app.add_typer(cases_app, name="cases")


@app.command("generate-synthetic")
def generate_synthetic_cmd(
    out: Path = typer.Option(
        Path("./data/synthetic"),
        "--out",
        "-o",
        help="Output directory for synthetic Amazon India CSV fixtures.",
    ),
) -> None:
    """Generate clearly labelled synthetic Amazon India CSVs and ground_truth.json."""
    paths = generate_synthetic_amazon_in_dataset(out)
    typer.echo(f"Generated synthetic fixtures in {out}:")
    typer.echo(f"  - Settlement:   {paths.settlement_csv}")
    typer.echo(f"  - Orders:       {paths.orders_csv}")
    typer.echo(f"  - Bank:         {paths.bank_csv}")
    typer.echo(f"  - Ground truth: {paths.ground_truth_json}")


@app.command("validate")
def validate_cmd(
    settlement: Path = typer.Option(..., "--settlement", help="Amazon India settlement CSV."),
    bank: Path = typer.Option(..., "--bank", help="Bank statement CSV."),
    orders: Path | None = typer.Option(None, "--orders", help="Optional orders CSV."),
) -> None:
    """Validate CSV structure, required columns, dates, and Decimal amounts."""
    try:
        s_res = parse_amazon_in_settlement(settlement, file_id="val_s", run_id="validate")
        b_res = parse_bank_csv(bank, file_id="val_b", run_id="validate")
        o_res = (
            parse_amazon_in_orders(orders, file_id="val_o", run_id="validate")
            if orders
            else None
        )
    except CsvIngestionError as exc:
        typer.echo(f"Validation failed: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    total_errors = len(s_res.errors) + len(b_res.errors) + (len(o_res.errors) if o_res else 0)
    typer.echo(
        f"Settlement rows: {s_res.row_count} valid={len(s_res.events)} errors={len(s_res.errors)}"
    )
    typer.echo(
        f"Bank rows:       {b_res.row_count} valid={len(b_res.events)} errors={len(b_res.errors)}"
    )
    if o_res is not None:
        typer.echo(
            f"Orders rows:     {o_res.row_count} "
            f"valid={len(o_res.events)} errors={len(o_res.errors)}"
        )
    for err in [*s_res.errors, *b_res.errors, *(o_res.errors if o_res else [])]:
        typer.echo(
            f"  [ERROR] {err.original_filename}:{err.source_row_number} - {err.message}",
            err=True,
        )
    if total_errors:
        raise typer.Exit(code=1)


@app.command("health-check")
def health_check_cmd(
    settlement: Path = typer.Option(..., "--settlement", help="Amazon India settlement CSV."),
    bank: Path = typer.Option(..., "--bank", help="Bank statement CSV."),
    orders: Path | None = typer.Option(None, "--orders", help="Optional orders CSV."),
    out: Path | None = typer.Option(
        None,
        "--out",
        "-o",
        help="Write report path (.html for styled owner report, otherwise Markdown).",
    ),
    payout_lag_days: int = typer.Option(5, "--payout-lag-days", min=0, max=30),
) -> None:
    """Run read-only Marketplace Settlement Health Check (0-100 rubric)."""
    try:
        s_res = parse_amazon_in_settlement(settlement, file_id="hc_s", run_id="healthcheck")
        b_res = parse_bank_csv(bank, file_id="hc_b", run_id="healthcheck")
        o_res = (
            parse_amazon_in_orders(orders, file_id="hc_o", run_id="healthcheck")
            if orders
            else None
        )
    except CsvIngestionError as exc:
        typer.echo(f"Health check failed: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    files = [settlement.name, bank.name] + ([orders.name] if orders else [])
    report = compute_health_check(
        s_res, b_res, o_res, payout_lag_days=payout_lag_days, files_analysed=files
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        content = (
            render_health_check_html(report)
            if out.suffix.lower() == ".html"
            else render_health_check_markdown(report)
        )
        out.write_text(content, encoding="utf-8")
        typer.echo(f"Health check report written to {out}")
    typer.echo(
        f"Score: {report.total_score}/100 ({report.readiness_band}) | "
        f"Expected: INR {report.expected_net_payout} | "
        f"Matched: INR {report.matched_bank_deposits} | "
        f"Unexplained variance: INR {report.unexplained_variance}"
    )


@app.command("reconcile")
def reconcile_cmd(
    settlement: Path = typer.Option(..., "--settlement", help="Amazon India settlement CSV."),
    bank: Path = typer.Option(..., "--bank", help="Bank statement CSV."),
    orders: Path | None = typer.Option(None, "--orders", help="Optional orders CSV."),
    output: Path = typer.Option(
        Path("./reports"), "--output", "-o", help="Output directory for generated reports."
    ),
    workspace: Path = typer.Option(
        Path("./payoutos.db"), "--workspace", help="Local SQLite workspace database path."
    ),
    period: str = typer.Option("default-period", "--period", help="Reconciliation period label."),
    payout_lag_days: int = typer.Option(5, "--payout-lag-days", min=0, max=30),
    as_of: str | None = typer.Option(None, "--as-of", help="Optional YYYY-MM-DD aging date."),
) -> None:
    """Ingest CSVs, run deterministic reconciliation, and write MD/HTML/JSON/CSV reports."""
    as_of_date: date | None = None
    if as_of:
        try:
            as_of_date = date.fromisoformat(as_of)
        except ValueError as exc:
            typer.echo(f"Invalid --as-of date {as_of!r}: expected YYYY-MM-DD", err=True)
            raise typer.Exit(code=2) from exc

    try:
        bundle = execute_reconciliation(
            workspace_path=workspace,
            period_id=period,
            settlement_csv=settlement,
            bank_csv=bank,
            orders_csv=orders,
            payout_lag_days=payout_lag_days,
            as_of_date=as_of_date,
        )
    except CsvIngestionError as exc:
        typer.echo(f"Ingestion failed: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    paths = write_reconciliation_reports(bundle, output)
    s = bundle.summary
    typer.echo(f"Run complete: {s.run_id} (period: {s.period_id})")
    typer.echo(
        f"  Events:      {s.imported_events_count} "
        f"(dups skipped: {s.duplicate_rows_detected}, errors: {s.import_errors_count})"
    )
    typer.echo(f"  Expected:    INR {s.total_expected_settlement}")
    typer.echo(f"  Bank total:  INR {s.total_bank_deposits}")
    typer.echo(
        f"  Matched:     INR {s.total_matched_amount} across {s.matches_count} payout match(es)"
    )
    typer.echo(f"  Unexplained: INR {s.unexplained_variance}")
    typer.echo(f"  Exceptions:  {s.exceptions_count}")
    typer.echo(f"  Reports:     {paths['markdown']}, {paths['html']}")


@cases_app.command("list")
def cases_list_cmd(
    workspace: Path = typer.Option(Path("./payoutos.db"), "--workspace"),
    state: CaseState | None = typer.Option(None, "--state"),
) -> None:
    """List investigation cases sorted by deterministic priority score."""
    if not workspace.exists():
        typer.echo(f"Workspace not found: {workspace}", err=True)
        raise typer.Exit(code=2)
    conn = connect_workspace(workspace)
    try:
        found = list_cases(conn, state=state)
    finally:
        conn.close()
    if not found:
        typer.echo("No matching investigation cases found.")
        return
    for c in found:
        typer.echo(
            f"{c.case_id} | {c.state.value} | {c.classification.value} | "
            f"INR {c.amount_at_issue} | priority={c.priority_score} | {c.title}"
        )


@cases_app.command("decide")
def cases_decide_cmd(
    workspace: Path = typer.Option(Path("./payoutos.db"), "--workspace"),
    case_id: str = typer.Option(..., "--case-id"),
    to_state: CaseState = typer.Option(..., "--to-state"),
    reviewer: str = typer.Option(..., "--reviewer"),
    reason: str = typer.Option(..., "--reason"),
    evidence_note: str = typer.Option("", "--evidence-note"),
) -> None:
    """Record an auditable human review decision on an investigation case."""
    if not workspace.exists():
        typer.echo(f"Workspace not found: {workspace}", err=True)
        raise typer.Exit(code=2)
    conn = connect_workspace(workspace)
    try:
        existing = load_case(conn, case_id)
        if existing is None:
            typer.echo(f"Case not found: {case_id}", err=True)
            raise typer.Exit(code=2)
        try:
            validate_case_transition(
                previous_state=existing.state,
                new_state=to_state,
                reviewer=reviewer,
                reason=reason,
                evidence_note=evidence_note,
            )
        except InvalidStateTransitionError as exc:
            typer.echo(f"Invalid transition: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        decision = CaseDecision(
            decision_id=f"dec_{uuid.uuid4().hex[:10]}",
            case_id=case_id,
            reviewer=reviewer.strip(),
            previous_state=existing.state,
            new_state=to_state,
            reason=reason.strip(),
            evidence_note=evidence_note.strip(),
        )
        record_case_decision(conn, decision)
        conn.commit()
    finally:
        conn.close()
    typer.echo(f"Updated {case_id}: {existing.state.value} -> {to_state.value} by {reviewer}")


@cases_app.command("explain")
def cases_explain_cmd(
    workspace: Path = typer.Option(Path("./payoutos.db"), "--workspace"),
    case_id: str = typer.Option(..., "--case-id"),
    allow_external_llm: bool = typer.Option(
        False,
        "--allow-external-llm",
        help=(
            "Explicit consent to send bounded case facts (including order IDs; "
            "no raw CSVs) to Sarvam AI."
        ),
    ),
    model: str = typer.Option("sarvam-105b", "--model", help="Sarvam AI model ID."),
    out: Path | None = typer.Option(None, "--out", "-o", help="Optional JSON output path."),
) -> None:
    """Generate an opt-in plain-English owner brief for one investigation case via Sarvam AI."""
    if not workspace.exists():
        typer.echo(f"Workspace not found: {workspace}", err=True)
        raise typer.Exit(code=2)
    conn = connect_workspace(workspace)
    try:
        existing = load_case(conn, case_id)
    finally:
        conn.close()
    if existing is None:
        typer.echo(f"Case not found: {case_id}", err=True)
        raise typer.Exit(code=2)
    try:
        brief = generate_sarvam_case_brief(
            existing,
            allow_external_llm=allow_external_llm,
            model=model,
        )
    except SarvamBriefError as exc:
        typer.echo(f"Brief generation skipped/failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(brief.model_dump_json(indent=2), encoding="utf-8")
        typer.echo(f"Saved AI brief to {out}")
    typer.echo(
        f"Case: {brief.case_id} | Model: {brief.model} | "
        f"Prompt: {brief.prompt_version} | AI-generated: {brief.ai_generated}"
    )
    typer.echo(f"Verified evidence: {', '.join(brief.cited_evidence_refs)}")
    typer.echo("")
    typer.echo(brief.to_plain_text())
    typer.echo("")
    typer.echo(f"Note: {brief.disclaimer}")


@app.command("summary")
def summary_cmd(
    workspace: Path = typer.Option(Path("./payoutos.db"), "--workspace"),
) -> None:
    """Print the latest reconciliation run summary from a local workspace."""
    if not workspace.exists():
        typer.echo(f"Workspace not found: {workspace}", err=True)
        raise typer.Exit(code=2)
    conn = connect_workspace(workspace)
    try:
        latest = load_latest_run_summary(conn)
    finally:
        conn.close()
    if latest is None:
        typer.echo("No reconciliation runs recorded in workspace.")
        raise typer.Exit(code=1)
    typer.echo(latest.model_dump_json(indent=2))

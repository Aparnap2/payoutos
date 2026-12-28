"""Opt-in Sarvam AI plain-language investigation brief generator.

Strict safety boundaries:
  - NEVER invoked during deterministic ingestion, matching, or invariant checks.
  - Requires explicit ``allow_external_llm=True`` consent.
  - Never modifies financial amounts, invents missing rows, or asserts money owed.
  - Never logs or prints API keys.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from payoutos.models import InvestigationCase

DEFAULT_SARVAM_ENDPOINT = "https://api.sarvam.ai/v1/chat/completions"
DEFAULT_SARVAM_MODEL = "sarvam-105b"
DEFAULT_TIMEOUT_SECONDS = 30.0

SYSTEM_PROMPT = (
    "You are an investigation briefing assistant for PayoutOS, an e-commerce settlement "
    "reconciliation tool for Indian marketplace sellers and their accountants. "
    "Explain the given deterministic investigation case in clear, calm, plain English "
    "suitable for a non-technical business owner. "
    "Strict rules:\n"
    "1. Use ONLY the exact numbers, dates, classifications, and file:row references supplied.\n"
    "2. Never change, round, or invent monetary amounts or order IDs.\n"
    "3. Never claim an unexplained variance is money owed, lost cash, fraud, or guaranteed "
    "recoverable.\n"
    "4. Never provide tax, GST, audit, or legal advice.\n"
    "5. Output concise plain text with three short headings: "
    "'What happened', 'What is uncertain', and 'Suggested next step'."
)


class SarvamBriefError(RuntimeError):
    """Raised when an opt-in Sarvam AI briefing request cannot be completed safely."""


class InvestigationBrief(BaseModel):
    """Auditable AI-generated explanation clearly separated from deterministic facts."""

    model_config = ConfigDict(strict=True, frozen=True)

    case_id: str
    provider: str = "sarvam_ai"
    model: str
    ai_generated: bool = True
    generated_at_iso: str
    plain_language_brief: str
    source_evidence_refs: tuple[str, ...]
    disclaimer: str = (
        "AI-generated summary of deterministic PayoutOS facts. "
        "Not accounting, audit, or tax advice. Verify against source CSV rows."
    )


def load_dotenv_key(key_name: str, env_path: Path = Path(".env")) -> str | None:
    """Read a single key from process environment or a local .env file without logging it."""
    val = os.environ.get(key_name)
    if val and val.strip():
        return val.strip()
    if not env_path.exists():
        return None
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == key_name:
            cleaned = v.strip().strip('"').strip("'")
            return cleaned or None
    return None


def build_case_prompt(case: InvestigationCase) -> str:
    """Serialize only bounded, non-PII case facts for plain-language explanation."""
    refs = [f"{lk.original_filename}:{lk.source_row_number}" for lk in case.evidence_links]
    payload = {
        "case_id": case.case_id,
        "classification": case.classification.value,
        "state": case.state.value,
        "currency": case.currency,
        "amount_at_issue": str(case.amount_at_issue),
        "event_date": case.event_date.isoformat(),
        "age_days": case.age_days,
        "title": case.title,
        "deterministic_explanation": case.explanation,
        "uncertainty_note": case.uncertainty_note,
        "recommended_next_step": case.recommended_next_step,
        "source_evidence_refs": refs,
    }
    return (
        "Write a concise plain-English owner brief for this PayoutOS investigation case.\n\n"
        + json.dumps(payload, indent=2)
    )


def generate_sarvam_case_brief(
    case: InvestigationCase,
    *,
    allow_external_llm: bool,
    api_key: str | None = None,
    model: str = DEFAULT_SARVAM_MODEL,
    endpoint: str = DEFAULT_SARVAM_ENDPOINT,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> InvestigationBrief:
    """Call Sarvam AI to produce an opt-in plain-language brief for one case.

    Requires ``allow_external_llm=True`` and a valid ``SARVAM_API_KEY``.
    """
    if not allow_external_llm:
        raise SarvamBriefError(
            "External LLM call blocked: pass --allow-external-llm to explicitly opt in."
        )
    resolved_key = api_key or load_dotenv_key("SARVAM_API_KEY")
    if not resolved_key:
        raise SarvamBriefError(
            "Missing SARVAM_API_KEY in environment or local .env file."
        )

    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_case_prompt(case)},
            ],
            "temperature": 0.2,
            "max_tokens": 2048,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "api-subscription-key": resolved_key,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw_text = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise SarvamBriefError(f"Sarvam AI HTTP error {exc.code}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise SarvamBriefError(f"Sarvam AI connection error: {exc.reason}") from exc

    parsed: dict[str, Any] = json.loads(raw_text)
    choices = parsed.get("choices")
    if not isinstance(choices, list) or not choices:
        raise SarvamBriefError("Sarvam AI returned no completion choices.")
    message = choices[0].get("message", {})
    content = str(message.get("content") or "").strip()
    if not content:
        raise SarvamBriefError("Sarvam AI returned empty final content (increase max_tokens).")

    refs = tuple(f"{lk.original_filename}:{lk.source_row_number}" for lk in case.evidence_links)
    return InvestigationBrief(
        case_id=case.case_id,
        model=str(parsed.get("model") or model),
        generated_at_iso=datetime.now(tz=UTC).isoformat(),
        plain_language_brief=content,
        source_evidence_refs=refs,
    )

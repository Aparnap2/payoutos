"""Opt-in Sarvam AI client routed through the strict Pydantic investigation harness.

Strict safety boundaries:
  - NEVER invoked during deterministic ingestion, matching, or invariant checks.
  - Requires explicit ``allow_external_llm=True`` consent.
  - Every response is validated by ``validate_brief_against_case``.
  - Structured invocation logging never prints API keys or raw CSV rows.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import structlog

from payoutos.investigation.harness import (
    HARNESS_SYSTEM_PROMPT,
    PROMPT_VERSION,
    HarnessValidationError,
    VerifiedInvestigationBrief,
    build_sandboxed_case_prompt,
    validate_brief_against_case,
)
from payoutos.models import InvestigationCase

DEFAULT_SARVAM_ENDPOINT = "https://api.sarvam.ai/v1/chat/completions"
DEFAULT_SARVAM_MODEL = "sarvam-105b"
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_ATTEMPTS = 1

logger = structlog.get_logger("payoutos.investigation")


class SarvamBriefError(RuntimeError):
    """Raised when an opt-in Sarvam AI briefing request cannot be completed safely."""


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


def generate_sarvam_case_brief(
    case: InvestigationCase,
    *,
    allow_external_llm: bool,
    api_key: str | None = None,
    model: str = DEFAULT_SARVAM_MODEL,
    endpoint: str = DEFAULT_SARVAM_ENDPOINT,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> VerifiedInvestigationBrief:
    """Call Sarvam AI and validate output strictly against deterministic case facts."""
    if not allow_external_llm:
        raise SarvamBriefError(
            "External LLM call blocked: pass --allow-external-llm to explicitly opt in."
        )
    resolved_key = api_key or load_dotenv_key("SARVAM_API_KEY")
    if not resolved_key:
        raise SarvamBriefError("Missing SARVAM_API_KEY in environment or local .env file.")

    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": HARNESS_SYSTEM_PROMPT},
                {"role": "user", "content": build_sandboxed_case_prompt(case)},
            ],
            "temperature": 0.1,
            "max_tokens": 2048,
        }
    ).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(1, max(1, max_attempts) + 1):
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
            parsed: dict[str, Any] = json.loads(raw_text)
            choices = parsed.get("choices")
            if not isinstance(choices, list) or not choices:
                raise SarvamBriefError("Sarvam AI returned no completion choices.")
            message = choices[0].get("message", {})
            content = str(message.get("content") or "").strip()
            if not content:
                raise SarvamBriefError(
                    "Sarvam AI returned empty final content (increase max_tokens)."
                )
            resolved_model = str(parsed.get("model") or model)
            brief = validate_brief_against_case(
                content,
                case,
                provider="sarvam_ai",
                model=resolved_model,
                generated_at_iso=datetime.now(tz=UTC).isoformat(),
            )
            logger.info(
                "llm_brief_validated",
                case_id=case.case_id,
                provider="sarvam_ai",
                model=resolved_model,
                prompt_version=PROMPT_VERSION,
                attempt=attempt,
                cited_refs_count=len(brief.cited_evidence_refs),
            )
            return brief
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            logger.warning(
                "llm_brief_transport_error",
                case_id=case.case_id,
                attempt=attempt,
                error=type(exc).__name__,
            )
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.warning(
                "llm_brief_invalid_json",
                case_id=case.case_id,
                attempt=attempt,
                error=type(exc).__name__,
            )
            raise SarvamBriefError(f"Sarvam AI returned invalid JSON: {exc}") from exc
        except HarnessValidationError as exc:
            logger.warning(
                "llm_brief_harness_rejected",
                case_id=case.case_id,
                attempt=attempt,
                reason=str(exc),
            )
            raise SarvamBriefError(f"Harness rejected LLM output: {exc}") from exc

    raise SarvamBriefError(f"Sarvam AI request failed after {max_attempts} attempt(s): {last_err}")

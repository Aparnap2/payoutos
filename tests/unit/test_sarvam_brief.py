"""Unit tests for the opt-in Sarvam AI client routed through the Pydantic harness."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from payoutos.investigation.sarvam_brief import SarvamBriefError, generate_sarvam_case_brief
from payoutos.models import (
    CaseEvidenceLink,
    CaseState,
    EvidenceRole,
    ExceptionClassification,
    InvestigationCase,
)


def _sample_case() -> InvestigationCase:
    return InvestigationCase(
        case_id="CASE-demo-007",
        run_id="run_demo",
        classification=ExceptionClassification.FEE_DISCREPANCY,
        state=CaseState.HUMAN_REVIEW,
        amount_at_issue=Decimal("4850.00"),
        event_date=date(2026, 12, 4),
        age_days=12,
        priority_score=Decimal("3395.00"),
        title="Possible fee variance on order 402-1000009-0000009",
        explanation="Fee exceeded configured 20% cap by INR 4850.00.",
        uncertainty_note="Unverified variance; category rate may differ.",
        recommended_next_step="Verify applicable fee schedule.",
        evidence_links=(
            CaseEvidenceLink(
                event_id="evt_1",
                original_filename="amazon_settlement.csv",
                source_row_number=15,
                evidence_role=EvidenceRole.PRIMARY,
            ),
        ),
    )


def test_blocks_external_llm_without_explicit_opt_in() -> None:
    with pytest.raises(SarvamBriefError, match="allow-external-llm"):
        generate_sarvam_case_brief(_sample_case(), allow_external_llm=False, api_key="fake-key")


def test_blocks_when_api_key_missing() -> None:
    with (
        patch("payoutos.investigation.sarvam_brief.load_dotenv_key", return_value=None),
        pytest.raises(SarvamBriefError, match="SARVAM_API_KEY"),
    ):
        generate_sarvam_case_brief(_sample_case(), allow_external_llm=True)


def test_generate_brief_validates_mocked_sarvam_json_via_harness() -> None:
    structured = json.dumps(
        {
            "case_id": "CASE-demo-007",
            "amount_at_issue": "4850.00",
            "currency": "INR",
            "facts": ["Order 402-1000009-0000009 shows INR 4850.00 variance above 20% cap."],
            "hypotheses": ["Category fee rate may legitimately exceed the generic cap."],
            "missing_evidence": ["Amazon India fee schedule for this SKU."],
            "recommended_next_step": "Verify fee schedule before considering any dispute.",
            "cited_evidence_refs": ["amazon_settlement.csv:15"],
        }
    )
    fake_payload = json.dumps(
        {"model": "sarvam-105b", "choices": [{"message": {"content": structured}}]}
    ).encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.read.return_value = fake_payload
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        brief = generate_sarvam_case_brief(
            _sample_case(),
            allow_external_llm=True,
            api_key="test-key-never-logged",
        )

    assert brief.ai_generated is True
    assert brief.model == "sarvam-105b"
    assert brief.amount_at_issue == Decimal("4850.00")
    assert brief.cited_evidence_refs == ("amazon_settlement.csv:15",)


def test_timeout_wrapped_as_sarvam_brief_error() -> None:
    with (
        patch("urllib.request.urlopen", side_effect=TimeoutError("timed out")),
        pytest.raises(SarvamBriefError, match="Sarvam AI request failed"),
    ):
        generate_sarvam_case_brief(
            _sample_case(), allow_external_llm=True, api_key="test-key-never-logged"
        )


def test_non_json_provider_reply_wrapped_as_sarvam_brief_error() -> None:
    mock_resp = MagicMock()
    mock_resp.read.return_value = b"<html>502 Bad Gateway</html>"
    mock_resp.__enter__.return_value = mock_resp

    with (
        patch("urllib.request.urlopen", return_value=mock_resp),
        pytest.raises(SarvamBriefError, match="invalid JSON"),
    ):
        generate_sarvam_case_brief(
            _sample_case(), allow_external_llm=True, api_key="test-key-never-logged"
        )


def test_cli_allow_external_llm_help_mentions_order_ids() -> None:
    from typer.testing import CliRunner

    from payoutos.cli import app

    res = CliRunner().invoke(app, ["cases", "explain", "--help"])
    assert res.exit_code == 0
    assert "order ID" in res.stdout or "order IDs" in res.stdout

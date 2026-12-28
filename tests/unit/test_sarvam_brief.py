"""Unit tests for the opt-in Sarvam AI investigation brief module (mocked HTTP)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from payoutos.investigation.sarvam_brief import (
    SarvamBriefError,
    build_case_prompt,
    generate_sarvam_case_brief,
)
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


def test_build_prompt_includes_exact_source_refs() -> None:
    prompt = build_case_prompt(_sample_case())
    assert "4850.00" in prompt
    assert "amazon_settlement.csv:15" in prompt
    assert "CASE-demo-007" in prompt


def test_generate_brief_parses_mocked_sarvam_response() -> None:
    fake_payload = json.dumps(
        {
            "model": "sarvam-105b",
            "choices": [
                {
                    "message": {
                        "content": (
                            "What happened: Order 402-1000009-0000009 shows an INR 4850.00 "
                            "variance above the 20% rule cap.\n"
                            "What is uncertain: Category fee rate may legitimately differ.\n"
                            "Suggested next step: Verify against the Amazon fee schedule."
                        )
                    }
                }
            ],
        }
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
    assert brief.source_evidence_refs == ("amazon_settlement.csv:15",)
    assert "4850.00" in brief.plain_language_brief

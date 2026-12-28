"""Unit tests for guarded investigation case state transitions."""

from __future__ import annotations

import pytest

from payoutos.engine.state_machine import InvalidStateTransitionError, validate_case_transition
from payoutos.models import CaseState


def test_terminal_transition_allowed_with_full_accountability() -> None:
    validate_case_transition(
        previous_state=CaseState.HUMAN_REVIEW,
        new_state=CaseState.EXPLAINED_LEGITIMATE,
        reviewer="ca_reviewer",
        reason="Timing cutoff confirmed",
        evidence_note="Bank statement Dec 17 row 4",
    )


def test_direct_jump_detected_to_resolved_forbidden() -> None:
    with pytest.raises(InvalidStateTransitionError):
        validate_case_transition(
            previous_state=CaseState.DETECTED,
            new_state=CaseState.RESOLVED,
            reviewer="owner",
            reason="Skip review",
            evidence_note="none",
        )


def test_terminal_transition_requires_evidence_note() -> None:
    with pytest.raises(InvalidStateTransitionError, match="evidence_note"):
        validate_case_transition(
            previous_state=CaseState.HUMAN_REVIEW,
            new_state=CaseState.EXPLAINED_LEGITIMATE,
            reviewer="owner",
            reason="Looks fine",
            evidence_note="   ",
        )

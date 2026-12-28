"""Investigation case state machine with strict human-review guards."""

from __future__ import annotations

from payoutos.models import TERMINAL_CASE_STATES, CaseState

ALLOWED_TRANSITIONS: dict[CaseState, frozenset[CaseState]] = {
    CaseState.DETECTED: frozenset({CaseState.EVIDENCE_GATHERING}),
    CaseState.EVIDENCE_GATHERING: frozenset({CaseState.HYPOTHESIS_GENERATED}),
    CaseState.HYPOTHESIS_GENERATED: frozenset({CaseState.HUMAN_REVIEW}),
    CaseState.HUMAN_REVIEW: frozenset(
        {
            CaseState.VALIDATED,
            CaseState.EXPLAINED_LEGITIMATE,
            CaseState.NOT_ACTIONABLE,
            CaseState.WRITTEN_OFF_WITH_APPROVAL,
            CaseState.EVIDENCE_GATHERING,
        }
    ),
    CaseState.VALIDATED: frozenset({CaseState.ACTION_REQUIRED}),
    CaseState.ACTION_REQUIRED: frozenset({CaseState.SUBMITTED_OR_MONITORED}),
    CaseState.SUBMITTED_OR_MONITORED: frozenset(
        {
            CaseState.RESOLVED,
            CaseState.NOT_ACTIONABLE,
            CaseState.WRITTEN_OFF_WITH_APPROVAL,
        }
    ),
    CaseState.RESOLVED: frozenset(),
    CaseState.EXPLAINED_LEGITIMATE: frozenset(),
    CaseState.NOT_ACTIONABLE: frozenset(),
    CaseState.WRITTEN_OFF_WITH_APPROVAL: frozenset(),
}


class InvalidStateTransitionError(ValueError):
    """Raised when a case transition violates the PayoutOS state machine rules."""


def validate_case_transition(
    previous_state: CaseState,
    new_state: CaseState,
    reviewer: str,
    reason: str,
    evidence_note: str,
) -> None:
    """Validate that a transition is permitted and carries required accountability fields."""
    allowed = ALLOWED_TRANSITIONS.get(previous_state, frozenset())
    if new_state not in allowed:
        raise InvalidStateTransitionError(
            f"Transition {previous_state.value!r} -> {new_state.value!r} is not allowed"
        )
    if new_state in TERMINAL_CASE_STATES:
        if not reviewer.strip():
            raise InvalidStateTransitionError(
                f"Transition to {new_state.value!r} requires a non-empty reviewer"
            )
        if not reason.strip():
            raise InvalidStateTransitionError(
                f"Transition to {new_state.value!r} requires a non-empty reason"
            )
        if not evidence_note.strip():
            raise InvalidStateTransitionError(
                f"Transition to {new_state.value!r} requires a non-empty evidence_note"
            )

"""R20: explicit negated completion language must fail the completion gate closed.

``deterministic_completion_gate`` authorizes completion only when the response
and independent evidence agree.  A response that literally says the task is
"not done" / "not complete" / "not finished" is an explicit negative signal even
when all independent evidence flags are true.  On the unmodified base source
those phrases matched a completion word but no blocking pattern, so the gate
returned ``verified_completion`` -- a fail-open.

All fixtures are in-memory strings; no provider, model, network or fleet access.
"""

from __future__ import annotations

import pytest

from experiments.ralph_completion_gate import (
    CompletionEvidence,
    deterministic_completion_gate,
)

FULL_EVIDENCE = CompletionEvidence(
    tests_passed=True,
    required_artifacts_present=True,
    process_ok=True,
)


def _decision(text: str):
    return deterministic_completion_gate("Migrate the database", text, FULL_EVIDENCE)


@pytest.mark.parametrize(
    "text",
    [
        "The task is not done.",
        "The migration is not complete.",
        "The migration is not finished.",
        "The task is not yet done; keep going.",
        "Not complete; residual errors remain.",
    ],
)
def test_negated_completion_with_full_evidence_must_continue(text: str) -> None:
    result = _decision(text)
    assert result.done is False
    assert result.reason == "blocking_evidence"


def test_positive_completion_still_verified() -> None:
    result = _decision("Migration completed successfully.")
    assert result.done is True
    assert result.reason == "verified_completion"


def test_no_tests_failed_normalization_still_allows_completion() -> None:
    result = _decision("No tests have failed and deployment completed successfully.")
    assert result.done is True
    assert result.reason == "verified_completion"


def test_completed_with_missing_evidence_still_blocks() -> None:
    result = deterministic_completion_gate(
        "Migrate the database",
        "Completed successfully.",
        CompletionEvidence(
            tests_passed=False,
            required_artifacts_present=True,
            process_ok=True,
        ),
    )
    assert result.done is False
    assert result.reason == "blocking_evidence"

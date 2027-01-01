"""Check deterministic worker timing independently of MongoDB."""

from datetime import timedelta

import pytest
from resolvedesk.worker.jobs import retry_delay


@pytest.mark.parametrize(
    ("attempt", "jitter", "milliseconds"),
    [(1, 0.0, 1000), (2, 0.5, 2125), (3, 1.0, 4250)],
)
def test_retry_delay_grows_with_attempts_and_bounded_jitter(
    attempt: int, jitter: float, milliseconds: int
) -> None:
    assert retry_delay(attempt, jitter) == timedelta(milliseconds=milliseconds)


@pytest.mark.parametrize(
    ("attempt", "jitter"), [(0, 0), (4, 0), (1, -0.01), (1, 1.01), (1, float("nan"))]
)
def test_retry_policy_rejects_out_of_range_inputs(attempt: int, jitter: float) -> None:
    with pytest.raises(ValueError):
        retry_delay(attempt, jitter)

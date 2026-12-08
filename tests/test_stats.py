"""Numerical check of docs/wilson.md against the suite's wilson()."""
import math

import pytest
from mujoco_agent_bench import wilson

Z2 = 1.959963984540054 ** 2


@pytest.mark.parametrize("n", [3, 5, 30])
def test_wilson_closed_forms_at_the_ends(n):
    assert wilson(0, n) == pytest.approx((0.0, Z2 / (n + Z2)))
    assert wilson(n, n) == pytest.approx((n / (n + Z2), 1.0))


def test_wilson_values_quoted_in_the_report():
    assert [round(x, 4) for x in wilson(0, 3)] == [0.0, 0.5615]
    assert [round(x, 4) for x in wilson(3, 3)] == [0.4385, 1.0]
    assert [round(x, 2) for x in wilson(1, 3)] == [0.06, 0.79]
    assert [round(x, 2) for x in wilson(2, 3)] == [0.21, 0.94]


@pytest.mark.parametrize("k,n", [(1, 3), (2, 5), (7, 30)])
def test_wilson_ends_are_the_roots_of_the_score_quadratic(k, n):
    p_hat = k / n
    for p in wilson(k, n):
        assert math.isfinite(p)
        assert (p_hat - p) ** 2 == pytest.approx(Z2 / n * p * (1 - p))


@pytest.mark.parametrize("n", [3, 5])
def test_wilson_actual_coverage_quoted_in_the_note(n):
    """Exact coverage over a grid of p: nominal 95% is between 0.83 and 1 at these n."""
    grid = [i / 1000 for i in range(1, 1000)]
    cover = [sum(math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)
                 if wilson(k, n)[0] <= p <= wilson(k, n)[1]) for p in grid]
    assert round(min(cover), 2) == 0.83 and round(max(cover), 2) == 1.0
    assert 0.35 < sum(c < 0.95 for c in cover) / len(cover) < 0.45

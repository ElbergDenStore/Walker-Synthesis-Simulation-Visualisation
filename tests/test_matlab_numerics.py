"""MATLAB's rounding and spacing. The user grids built with them are compared in tests/reference."""

import numpy as np
import pytest

from walkersim.matlab_numerics import linspace, round_half_up


def test_halves_are_rounded_up_as_in_matlab() -> None:
    assert [round_half_up(value) for value in (0.4, 0.5, 1.5, 2.5, 3.49)] == [0, 1, 2, 3, 3]


@pytest.mark.parametrize(("first", "last", "count"), [(54.6, 83.7, 56), (-60, 60, 33), (500, 1200, 71)])
def test_linspace_is_even_and_has_both_ends(first: float, last: float, count: int) -> None:
    values = linspace(first, last, count)
    assert (len(values), values[0], values[-1]) == (count, first, last)
    np.testing.assert_allclose(values, np.linspace(first, last, count), rtol=1e-14, atol=1e-13)


def test_a_range_around_zero_is_exactly_symmetric() -> None:
    values = linspace(-0.3, 0.3, 42)
    np.testing.assert_array_equal(values, -values[::-1])


def test_a_single_value_is_the_last() -> None:
    assert linspace(1, 3, 1).tolist() == [3.0]

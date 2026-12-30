"""The grid of a generated P.618 table. Its values are checked in tests/reference/test_p618.py."""

import numpy as np
import pytest

from walkersim.link.p618_generation import _grid


def test_the_grid_reaches_both_limits_of_a_region_that_is_not_a_whole_number_of_steps_wide():
    np.testing.assert_allclose(_grid((30.83, 33.5), 1.0), [30.83, 31.83, 32.83, 33.5])


@pytest.mark.parametrize("step_deg", [0.1, 0.25, 1.0])
def test_the_upper_limit_of_a_whole_number_of_steps_appears_once(step_deg: float):
    grid = _grid((54.58, 57.58), step_deg)
    assert grid[-1] == 57.58
    np.testing.assert_allclose(np.diff(grid), step_deg)

"""What the beams of one satellite radiate: the kernel against its twin, and cases known by hand."""

import numpy as np
import pytest

from tests.link.beam_grids import GRIDS, grid_of
from walkersim.link.kernels import beam_pattern
from walkersim.reference import beam_gain

# Powers are compared relative to the strongest beam's centre. The phase N pi/2 u of the array factor goes up
# to 100 (64 elements) and is rounded to 1e-14, so a field is off by a few 1e-14 of the field at the centre,
# and a power by twice that.
POWER_TOLERANCE = 1e-12


def random_directions(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    random = np.random.default_rng(seed)
    distance, angle = np.sqrt(random.uniform(0, 0.75, count)), random.uniform(0, 2 * np.pi, count)
    return distance * np.cos(angle), distance * np.sin(angle)


@pytest.mark.parametrize("grid_name", GRIDS)
@pytest.mark.parametrize("seed", range(5))
def test_kernel_equals_twin(seed: int, grid_name: str) -> None:
    grid = GRIDS[grid_name]()
    pattern = beam_pattern(grid)
    strongest_mW_Hz = 10 ** (grid.EIRP_density_dBm_Hz.max() / 10)
    u, v = random_directions(seed, 300)
    # Some directions at a beam's centre or very close to it, where the formula is nearly 0 / 0.
    u[:20], v[:20] = grid.u_center[:20].mean(), grid.v_center[0]
    u[20:30], v[20:30] = grid.u_center[0], grid.v_center[0] + np.logspace(-18, -2, 10)

    np.testing.assert_array_equal(pattern.nearest_beam(u, v), beam_gain.nearest_beam(grid, u, v))
    beam = np.random.default_rng(seed).integers(0, grid.num_beams, len(u))
    np.testing.assert_allclose(
        pattern.EIRP_density_mW_Hz(beam, u, v) / strongest_mW_Hz,
        beam_gain.EIRP_density_mW_Hz(grid, beam, u, v) / strongest_mW_Hz,
        rtol=0,
        atol=POWER_TOLERANCE,
    )
    twin_sum = [beam_gain.co_channel_EIRP_density_mW_Hz(grid, *each) for each in zip(beam, u, v, strict=True)]
    np.testing.assert_allclose(
        pattern.co_channel_EIRP_density_mW_Hz(beam, u, v) / strongest_mW_Hz,
        np.array(twin_sum) / strongest_mW_Hz,
        rtol=0,
        atol=POWER_TOLERANCE,
    )


def test_the_first_of_equally_near_beams_serves() -> None:
    """Beams 1 to 3 have the same centre, and beam 0 is further away."""
    pattern = beam_pattern(grid_of([0.3, 0.1, 0.1, 0.1], [0, 0.1, 0.1, 0.1]))
    assert pattern.nearest_beam(0.12, 0.05) == 1


def test_a_beam_has_its_full_power_at_its_centre_and_half_at_the_half_power_radius() -> None:
    pattern = beam_pattern(grid_of([0.3], [0.2], num_elements=20))
    assert pattern.EIRP_density_mW_Hz(0, 0.3, 0.2) == 1
    half_power_radius = 2 * 1.391 / (np.pi * 20)
    # The element faces the beam and loses next to nothing 2.5 degrees away.
    assert pattern.EIRP_density_mW_Hz(0, 0.3 + half_power_radius, 0.2) == pytest.approx(0.5, abs=0.003)


def test_only_beams_on_the_same_channel_add_up() -> None:
    """Four beams at one place, three of them on channel 0."""
    pattern = beam_pattern(grid_of([0, 0, 0, 0], [0, 0, 0, 0], channel=[0, 1, 0, 0]))
    assert pattern.co_channel_EIRP_density_mW_Hz(0, 0, 0) == pytest.approx(3)
    assert pattern.co_channel_EIRP_density_mW_Hz(1, 0, 0) == pytest.approx(1)


def test_arrays_of_different_length_are_refused() -> None:
    with pytest.raises(ValueError, match="at least one beam"):
        beam_pattern(grid_of([0, 0], [0]))

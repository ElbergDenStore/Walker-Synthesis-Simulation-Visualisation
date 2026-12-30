"""Walker elements: the C++ kernel against its NumPy twin, and what defines each kind."""

import numpy as np
import pytest

from walkersim import propagation
from walkersim.reference import walker_elements
from walkersim.synthesis.plane_spacing import designed_seam_ratio

SEEDS = range(20)


def as_array(orbits: list) -> np.ndarray:
    """Return `[satellite, element]`."""
    return np.array(
        [(o.radius_m, o.inclination_rad, o.ascending_node_rad, o.argument_of_latitude_rad) for o in orbits]
    )


def random_size(random: np.random.Generator) -> tuple[float, float, int, int]:
    """Return orbit height, inclination, planes and satellites per plane."""
    return random.uniform(300e3, 2000e3), random.uniform(0, 180), *map(int, random.integers(1, 40, 2))


@pytest.mark.parametrize("seed", SEEDS)
def test_kernel_equals_twin_for_walker_delta(seed: int) -> None:
    random = np.random.default_rng(seed)
    size = random_size(random)
    phasing = int(random.integers(0, size[2]))
    kernel = propagation.walker_delta_orbits(*size, phasing)
    twin = walker_elements.walker_delta_orbits(*size, phasing)
    np.testing.assert_allclose(as_array(kernel), as_array(twin), rtol=1e-12)


@pytest.mark.parametrize("seed", SEEDS)
def test_kernel_equals_twin_for_walker_star(seed: int) -> None:
    random = np.random.default_rng(seed)
    arguments = (*random_size(random), random.uniform(0, 1.5))
    kernel = propagation.walker_star_orbits_with_seam(*arguments)
    twin = walker_elements.walker_star_orbits(*arguments)
    np.testing.assert_allclose(as_array(kernel), as_array(twin), rtol=1e-12)


def test_satellites_are_numbered_plane_by_plane() -> None:
    orbits = as_array(
        propagation.walker_delta_orbits(1000e3, 75.0, num_planes=4, sats_per_plane=13, phasing=2)
    )
    nodes_deg = np.rad2deg(orbits[:, 2]).reshape(4, 13)
    slots_deg = np.rad2deg(orbits[:, 3]).reshape(4, 13)
    np.testing.assert_allclose(nodes_deg, np.repeat([[0], [90], [180], [270]], 13, axis=1))
    np.testing.assert_allclose(slots_deg[0], np.arange(13) * 360 / 13)
    np.testing.assert_allclose(slots_deg[1] - slots_deg[0], 2 * 360 / 52)


def test_walker_star_nodes_and_seam_fill_180_degrees() -> None:
    orbits = as_array(propagation.walker_star_orbits(510e3, 90.0, 7, 22, 54.0, 20.0))
    nodes_deg = np.rad2deg(orbits[::22, 2])
    seam_ratio = designed_seam_ratio(510e3, 90.0, 22, 54.0, 20.0)
    assert 0 < seam_ratio < 1
    assert nodes_deg[-1] + seam_ratio * nodes_deg[1] == pytest.approx(180)


def test_single_plane_without_continuous_street_still_has_positions() -> None:
    orbits = as_array(propagation.walker_star_orbits(510e3, 90.0, 1, 3, 0.0, 20.0))
    np.testing.assert_array_equal(orbits[:, 2], 0)

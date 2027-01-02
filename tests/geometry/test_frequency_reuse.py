"""Channels of a hexagonal grid: which numbers are possible, and that beams on one channel are far apart."""

import numpy as np
import pytest

from walkersim.geometry.frequency_reuse import cluster_steps, reuse_channels
from walkersim.link.beams import hexagonal_beams, lattice_to_uv

CLUSTER_SIZES = [1, 3, 4, 7, 9, 12, 13, 16, 19, 21, 25, 27, 28, 31, 36, 37, 39, 43, 48, 49]


def square_of_cells(half_width: int = 30) -> tuple[np.ndarray, np.ndarray]:
    steps = np.arange(-half_width, half_width + 1)
    columns, rows = np.meshgrid(steps, steps, indexing="ij")
    return columns.ravel(), rows.ravel()


def test_the_possible_numbers_of_channels() -> None:
    assert [number for number in range(-1, 50) if cluster_steps(number)] == CLUSTER_SIZES


@pytest.mark.parametrize("num_channels", CLUSTER_SIZES)
def test_the_nearest_cell_on_the_same_channel_is_as_far_as_the_number_allows(num_channels: int) -> None:
    """In a hexagonal grid with cells of outer radius 1 and N channels the distance is sqrt(3 N). That is more
    than the sqrt(3) between adjacent cells for every N above 1."""
    column, row = square_of_cells()
    channel = reuse_channels(column, row, num_channels)
    u, v = lattice_to_uv(column, row, beam_radius=1)
    for middle in np.flatnonzero((np.abs(column) <= 3) & (np.abs(row) <= 3)):
        distance = np.hypot(u - u[middle], v - v[middle])
        same = (channel == channel[middle]) & (distance > 0)
        assert distance[same].min() == pytest.approx(np.sqrt(3 * num_channels))
        assert np.count_nonzero(np.isclose(distance[same], np.sqrt(3 * num_channels))) == 6


@pytest.mark.parametrize("num_channels", [3, 4, 7, 9, 12])
def test_every_channel_has_nearly_the_same_number_of_beams(num_channels: int) -> None:
    grid = hexagonal_beams(38.5, 1000e3, 20, -115, num_channels)
    beams_per_channel = np.bincount(grid.channel)
    assert len(beams_per_channel) == num_channels
    # Only the edge of the grid makes a difference.
    assert np.ptp(beams_per_channel) <= 0.05 * grid.num_beams / num_channels


def test_other_numbers_are_refused() -> None:
    with pytest.raises(ValueError, match="cannot have 5 channels"):
        reuse_channels(np.array([0]), np.array([0]), 5)

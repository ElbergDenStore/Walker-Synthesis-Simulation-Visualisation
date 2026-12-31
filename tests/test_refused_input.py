"""Numbers from Python that point outside the arrays of the C++ core are refused, and the message names them.

The kernels trust their input, so without these checks they would read whatever stands next to the array.
"""

from collections.abc import Callable
from datetime import UTC, datetime

import numpy as np
import pytest

from tests.link.beam_grids import grid_of
from walkersim import _core, gpu
from walkersim.config import load_preset
from walkersim.coverage import NO_SATELLITE
from walkersim.link.beams import NO_BEAM
from walkersim.link.kernels import beam_pattern, beam_signals
from walkersim.propagation import kepler_propagator, walker_delta_orbits

NUM_SATS = 6
EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)


def three_beams() -> _core.BeamPattern:
    return beam_pattern(grid_of([0, 0.1, 0.2], [0, 0, 0]))


@pytest.mark.parametrize("beam", [NO_BEAM, 3, 1_000_000])
@pytest.mark.parametrize("question", ["EIRP_density_mW_Hz", "co_channel_EIRP_density_mW_Hz"])
def test_a_beam_that_does_not_exist(question: str, beam: int) -> None:
    ask = getattr(three_beams(), question)
    assert np.isfinite(ask([0, 2], 0, 0)).all()
    with pytest.raises(ValueError, match=rf"beam holds {beam}, .* 0 to 2"):
        ask([0, beam], 0, 0)


@pytest.mark.parametrize("direction", [(np.nan, 0), (0, np.nan), (np.inf, 0)])
def test_no_beam_is_nearest_to_a_direction_that_is_not_a_number(direction: tuple[float, float]) -> None:
    with pytest.raises(ValueError, match="not finite"):
        three_beams().nearest_beam(*direction)


def test_a_beam_centre_that_is_not_a_number() -> None:
    with pytest.raises(ValueError, match="nan"):
        beam_pattern(grid_of([0, np.nan], [0, 0]))


def signals_from(serving_satellite: int, latitude_deg: float = 0.0) -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 2, NUM_SATS // 2, 0), EPOCH)
    link = load_preset("default_walker_star").link
    serving = np.array([[NO_SATELLITE, serving_satellite]])
    beam_signals(propagator, grid_of([0], [0]), link, [latitude_deg], [0.0], [0.0, 60.0], serving)


@pytest.mark.parametrize("satellite", [-2, NUM_SATS, 1_000_000])
def test_a_serving_satellite_that_the_constellation_does_not_have(satellite: int) -> None:
    signals_from(NUM_SATS - 1)
    with pytest.raises(ValueError, match=rf"serving_satellite holds {satellite}, .* -1 to 5"):
        signals_from(satellite)


def test_a_user_whose_place_is_not_a_number_has_no_serving_beam() -> None:
    with pytest.raises(ValueError, match="not finite"):
        signals_from(0, latitude_deg=np.nan)


@pytest.mark.parametrize("satellite", [-1, 3, 1_000_000])
def test_a_link_to_a_satellite_that_does_not_exist(satellite: int) -> None:
    is_gateway = [True, False, False]
    assert _core.hops_to_gateway([[0, 1], [1, 2]], is_gateway, 9) == [0, 1, 2]
    with pytest.raises(ValueError, match=rf"links holds {satellite}, .* 0 to 2"):
        _core.hops_to_gateway([[0, 1], [1, satellite]], is_gateway, 9)


@pytest.mark.parametrize("convert", [_core.geodetic_to_ecef, _core.ecef_to_geodetic])
@pytest.mark.parametrize("num_columns", [2, 4])
def test_points_without_three_coordinates(
    convert: Callable[[np.ndarray], np.ndarray], num_columns: int
) -> None:
    with pytest.raises(ValueError, match=rf"three numbers .* not {num_columns}"):
        convert(np.ones((5, num_columns)))


@pytest.fixture
def device() -> str:
    """The name of an OpenCL device. A test that asks for one is skipped where there is none."""
    try:
        devices = gpu.devices()
    except LookupError as error:
        pytest.skip(str(error))
    if not devices:
        pytest.skip("no OpenCL device")
    return devices[0].name


def test_latitudes_and_longitudes_of_different_length_on_a_device(device: str) -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0), EPOCH)
    with pytest.raises(ValueError, match="same length"):
        gpu._gpu.visible_on_device(gpu.device_index(device), propagator, [0.0], [0.0, 1.0], [0.0], 20.0)


@pytest.mark.parametrize(("num_sats", "users_deg"), [(0, [0.0]), (1, [])])
def test_nothing_to_compute_on_a_device(device: str, num_sats: int, users_deg: list[float]) -> None:
    """The number of cells and of tests per time step is a divisor there."""
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0)[:num_sats], EPOCH)
    with pytest.raises(ValueError, match="at least one user and one satellite"):
        gpu.coverage_kernel(device)(propagator, users_deg, users_deg, [0.0], 20.0)

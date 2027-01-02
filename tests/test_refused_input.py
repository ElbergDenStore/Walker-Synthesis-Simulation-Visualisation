"""Numbers from Python that point outside the arrays of the C++ core are refused, and the message names them.

The kernels trust their input, so without these checks they would read whatever stands next to the array.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

import numpy as np
import pytest

from tests.link.beam_grids import grid_of
from walkersim import _core, gpu
from walkersim.config import load_preset
from walkersim.coverage import NO_SATELLITE, find_first_gap, simulate_coverage, simulate_service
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


@pytest.mark.parametrize("beam", [1.7, np.nan, np.array([2**32]), np.array([2.0**32]), "first"])
def test_a_beam_number_that_would_change_when_converted(beam: object) -> None:
    with pytest.raises(ValueError, match="must be whole and from 0 to 2|must be an array of numbers"):
        three_beams().EIRP_density_mW_Hz(beam, 0, 0)


def test_whole_numbers_are_beam_numbers_in_any_type() -> None:
    expected = three_beams().EIRP_density_mW_Hz(np.array([0, 2], dtype=np.int32), 0, 0)
    for beams in ([0, 2], [0.0, 2.0], np.array([0, 2], dtype=np.uint8), np.array([0, 9, 2])[::2]):
        np.testing.assert_array_equal(three_beams().EIRP_density_mW_Hz(beams, 0, 0), expected)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"num_elements_u": 0}, "antenna of 0 x 8 elements"),
        ({"num_elements_v": -1}, "antenna of 8 x -1 elements"),
        ({"EIRP_density_dBm_Hz": np.array([0, np.nan])}, "EIRP density is nan"),
        ({"steering_loss_cos_exponent": np.nan}, "exponent of the steering loss is nan"),
        ({"channel": np.array([0, -3])}, "channel holds -3, .* 0 to 1"),
        ({"channel": np.array([0, 2_000_000_000])}, "channel holds 2000000000, .* 0 to 1"),
        ({"channel": np.array([0, 0.5])}, "channel holds 0.5, .* whole"),
    ],
)
def test_beams_that_mean_nothing(change: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        beam_pattern(replace(grid_of([0, 0.1], [0, 0]), **change))


@pytest.mark.parametrize("name", ["serving_satellite", "serving_beam"])
def test_a_serving_satellite_or_beam_that_is_not_whole(name: str) -> None:
    arrays = {"serving_satellite": [[0, NO_SATELLITE]], "serving_beam": [[0, NO_BEAM]]}
    assert _core.users_in_beam(**arrays).tolist() == [[1, 0]]
    with pytest.raises(ValueError, match=f"{name} holds 0.5"):
        _core.users_in_beam(**arrays | {name: [[0.5, 0]]})


@pytest.mark.parametrize("simulate", [simulate_coverage, simulate_service, find_first_gap])
@pytest.mark.parametrize(("users_deg", "times_s"), [([], [0.0]), ([0.0], [])])
def test_a_simulation_without_users_or_time_steps(
    simulate: Callable, users_deg: list[float], times_s: list[float]
) -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0), EPOCH)
    core = getattr(_core, simulate.__name__)
    for function in (simulate, core):
        with pytest.raises(ValueError, match="at least one user and one time step"):
            function(propagator, users_deg, users_deg, times_s, 20.0)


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


@pytest.mark.parametrize(
    ("links", "message"),
    [
        ([], r"to give no links, use np.empty\(\(0, 2\)\)"),
        ([[0, -1]], "possible_links holds -1"),
        ([[0, 1.5]], "possible_links holds 1.5"),
    ],
)
def test_links_that_mean_nothing(links: list, message: str) -> None:
    def backhaul_with(links: object) -> _core.Backhaul:
        return _core.Backhaul(
            latitude_deg=[0.0],
            longitude_deg=[0.0],
            height_m=[0.0],
            min_elevation_deg=[10.0],
            possible_links=links,
            min_grazing_altitude_m=80e3,
            max_range_m=5e6,
            max_num_hops=9,
        )

    assert len(backhaul_with(np.empty((0, 2))).possible_links) == 0
    with pytest.raises(ValueError, match=message):
        backhaul_with(links)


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


@pytest.mark.parametrize("function", ["simulate_coverage", "visible_on_device"])
@pytest.mark.parametrize("index", [-1, 1_000_000])
def test_a_device_that_does_not_exist(device: str, function: str, index: int) -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0), EPOCH)
    num_devices = len(gpu.devices())
    with pytest.raises(ValueError, match=f"no OpenCL device {index}: this machine has {num_devices},"):
        getattr(gpu._gpu, function)(index, propagator, [0.0], [0.0], [0.0], 20.0)


def test_latitudes_and_longitudes_of_different_length_on_a_device(device: str) -> None:
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0), EPOCH)
    with pytest.raises(ValueError, match="same length"):
        gpu._gpu.visible_on_device(gpu.device_index(device), propagator, [0.0], [0.0, 1.0], [0.0], 20.0)


@pytest.mark.parametrize(("num_sats", "users_deg"), [(0, [0.0]), (1, [])])
def test_nothing_to_compute_on_a_device(device: str, num_sats: int, users_deg: list[float]) -> None:
    """The number of cells and of tests per time step is a divisor there."""
    propagator = kepler_propagator(walker_delta_orbits(1000e3, 60, 1, 1, 0)[:num_sats], EPOCH)
    with pytest.raises(ValueError, match=r"at least one (user|satellite)"):
        gpu.coverage_kernel(device)(propagator, users_deg, users_deg, [0.0], 20.0)

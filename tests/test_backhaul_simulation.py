"""Simulations in which a satellite needs a ground station: by hand, against the twins, and with a link."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from tests.quick_presets import quick_preset
from walkersim import _core
from walkersim.backhaul import create_backhaul
from walkersim.config import (
    BackhaulConfig,
    ConstellationConfig,
    GroundStationConfig,
    InterSatelliteLinkConfig,
    SimulationConfig,
    UserConfig,
)
from walkersim.constants import (
    EARTH_GRAVITATIONAL_PARAMETER_m3_s2,
    EARTH_RADIUS_EQUATOR_m,
    EARTH_ROTATION_RATE_rad_s,
)
from walkersim.coverage import (
    NO_SATELLITE,
    find_first_gap,
    simulate_coverage,
    simulate_service,
)
from walkersim.propagation import kepler_propagator, walker_delta_orbits
from walkersim.reference.backhaul import satellites_with_backhaul
from walkersim.reference.visibility import first_gap, service_history
from walkersim.results import load_run, save_run
from walkersim.simulate import simulate
from walkersim.users import equal_area_users

SVALBARD = GroundStationConfig(name="Svalbard", latitude_deg=78.2, longitude_deg=15.4)

# A ring of 8 satellites over the equator, a user at 0 degrees east and a ground station half a slot further.

ORBIT_RADIUS_m = EARTH_RADIUS_EQUATOR_m + 1000e3
SLOT_DEG = 360 / 8
STATION = GroundStationConfig(name="Half a slot east", latitude_deg=0, longitude_deg=SLOT_DEG / 2)
NUM_STEPS = 9000


def reach_deg(min_elevation_deg: float) -> float:
    """Return how far from a satellite, as an angle at the Earth's centre, a place on the equator sees it."""
    cosine = EARTH_RADIUS_EQUATOR_m / ORBIT_RADIUS_m * np.cos(np.radians(min_elevation_deg))
    return np.degrees(np.arccos(cosine)) - min_elevation_deg


def equatorial_ring(backhaul: BackhaulConfig | None) -> SimulationConfig:
    """Return a simulation over the time in which the ring moves on by one slot, over the turning Earth."""
    mean_motion_rad_s = np.sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / ORBIT_RADIUS_m**3)
    time_per_slot_s = np.radians(SLOT_DEG) / (mean_motion_rad_s - EARTH_ROTATION_RATE_rad_s)
    sample_time_s = time_per_slot_s / NUM_STEPS
    return SimulationConfig(
        start_time_utc=datetime(2025, 6, 1, tzinfo=UTC),
        duration_s=(NUM_STEPS - 1) * sample_time_s,
        sample_time_s=sample_time_s,
        min_elevation_deg=20,
        latitude_range_deg=(0, 0),
        constellation=ConstellationConfig(
            kind="delta", orbit_height_m=1000e3, inclination_deg=0, num_planes=1, sats_per_plane=8, phasing=0
        ),
        users=UserConfig(kind="random", num_ues=1, longitude_range_deg=(0, 0)),
        backhaul=backhaul,
    )


# The user sees a satellite while it is within 15.7 degrees. The station sees none while its two nearest ones
# are both between 21.6 and 22.5 degrees away; one of them then stands within 0.9 degrees of the user.
USER_REACH_DEG = reach_deg(20)
UNSEEN_DEG = SLOT_DEG / 2 - reach_deg(10)

BENT_PIPE = BackhaulConfig(ground_stations=(STATION,))
THROUGH_LINKS = replace(BENT_PIPE, inter_satellite_links=InterSatelliteLinkConfig())
# Two neighbours look at each other through an altitude of 438 km.
LINKS_TOO_LOW = replace(
    BENT_PIPE, inter_satellite_links=InterSatelliteLinkConfig(min_grazing_altitude_m=450e3)
)


@pytest.mark.parametrize(
    ("backhaul", "covered_deg"),
    [
        (None, 2 * USER_REACH_DEG),
        # The satellite that the user sees must be on the station's side.
        (BENT_PIPE, USER_REACH_DEG - UNSEEN_DEG),
        # It may be on either side, as long as the station sees any satellite of the ring.
        (THROUGH_LINKS, 2 * (USER_REACH_DEG - UNSEEN_DEG)),
        (LINKS_TOO_LOW, USER_REACH_DEG - UNSEEN_DEG),
    ],
    ids=["users only", "bent pipe", "through links", "links too low"],
)
def test_the_covered_time_of_an_equatorial_ring(backhaul, covered_deg: float) -> None:
    computed_pct = simulate(equatorial_ring(backhaul)).summary["mean_coverage_pct"]
    # Each end of a covered time falls between two samples; there are at most four ends.
    assert computed_pct == pytest.approx(100 * covered_deg / SLOT_DEG, abs=100 * 4 / NUM_STEPS)


def test_the_four_answers_of_the_ring_are_different() -> None:
    assert 0.5 < UNSEEN_DEG < 1.5
    assert 2 * USER_REACH_DEG / SLOT_DEG < 0.75


# The simulation loop against the twins

EPOCH = datetime(2025, 6, 1, 12, tzinfo=UTC)
ORBITS = walker_delta_orbits(1000e3, 76.0, 8, 8, 3)
USERS = equal_area_users((54.6, 83.7), (-180, 180), 150)
TIMES_s = np.arange(0, 6 * 3600, 60.0)
PROBLEM = (kepler_propagator(ORBITS, EPOCH), USERS.latitude_deg, USERS.longitude_deg, TIMES_s)


@pytest.fixture(scope="module")
def positions_m() -> np.ndarray:
    return PROBLEM[0].positions_ecef(TIMES_s)


@pytest.fixture(scope="module", params=[1, 2, 3], ids=lambda hops: f"{hops} hops")
def max_num_hops(request) -> int:
    return request.param


@pytest.fixture(scope="module")
def backhaul(max_num_hops: int) -> _core.Backhaul:
    links = InterSatelliteLinkConfig(max_num_hops=max_num_hops)
    config = BackhaulConfig(ground_stations=(SVALBARD,), inter_satellite_links=links)
    return create_backhaul(config, "delta", ORBITS, 8)


@pytest.fixture(scope="module")
def is_usable(positions_m: np.ndarray, backhaul: _core.Backhaul, max_num_hops: int) -> np.ndarray:
    """Return which satellites are connected according to the twin, `[time, satellite]`."""
    rule = ([SVALBARD], backhaul.possible_links, 80e3, np.inf, max_num_hops)
    return np.array([satellites_with_backhaul(at_one_time, *rule) for at_one_time in positions_m])


def test_the_nearest_connected_satellite_serves(positions_m, backhaul, is_usable) -> None:
    service = simulate_service(*PROBLEM, 20.0, backhaul=backhaul)
    twin = service_history(positions_m, *PROBLEM[1:3], 20.0, is_usable)
    np.testing.assert_array_equal(service.num_visible, twin.num_visible)
    np.testing.assert_array_equal(service.serving_satellite, twin.serving_satellite)
    np.testing.assert_allclose(service.slant_range_m, twin.slant_range_m, rtol=1e-12)

    ue, step = np.nonzero(service.serving_satellite != NO_SATELLITE)
    assert is_usable[step, service.serving_satellite[ue, step]].all()
    without = simulate_service(*PROBLEM, 20.0)
    assert (service.num_visible <= without.num_visible).all()
    is_other = (service.serving_satellite != without.serving_satellite) & (service.num_visible > 0)
    assert is_other.any()  # somewhere the nearest satellite was not connected, and the next one served


def test_the_first_gap_equals_the_twin(positions_m, backhaul, is_usable) -> None:
    nums_in_view = set()
    for first_step in range(0, 300, 20):
        problem = (*PROBLEM[:3], TIMES_s[first_step:])
        expected = first_gap(positions_m[first_step:], *PROBLEM[1:3], 18.0, is_usable[first_step:])
        computed = find_first_gap(*problem, 18.0, backhaul=backhaul)
        assert (computed is None) == (expected is None)
        if expected is not None:
            assert (computed.time_step, computed.ue) == (expected.time_step, expected.ue)
            assert computed.num_in_view == expected.num_in_view
            assert computed.best_elevation_deg == pytest.approx(expected.best_elevation_deg, abs=1e-9)
            nums_in_view.add(computed.num_in_view)
    assert max(nums_in_view) > 0


def test_threads_and_blocks_do_not_change_a_bit(backhaul) -> None:
    for simulation in (_core.simulate_coverage, _core.simulate_service, _core.find_first_gap):
        expected = simulation(*PROBLEM, 20.0, 1, len(TIMES_s), backhaul)
        for num_threads, time_steps_per_block in ((2, 7), (4, 100), (3, 1)):
            computed = simulation(*PROBLEM, 20.0, num_threads, time_steps_per_block, backhaul)
            np.testing.assert_equal(computed, expected)


def test_a_backhaul_that_all_satellites_have_changes_nothing() -> None:
    everywhere = tuple(
        GroundStationConfig(name="", latitude_deg=latitude, longitude_deg=longitude, min_elevation_deg=0)
        for latitude in range(-80, 81, 20)
        for longitude in range(-180, 180, 20)
    )
    backhaul = create_backhaul(BackhaulConfig(ground_stations=everywhere), "delta", ORBITS, 8)
    for simulation in (_core.simulate_coverage, _core.simulate_service, _core.find_first_gap):
        np.testing.assert_equal(simulation(*PROBLEM, 20.0, backhaul=backhaul), simulation(*PROBLEM, 20.0))


def test_a_gap_says_whether_there_was_a_satellite_in_view() -> None:
    """Nothing is in view of a station at the South Pole for hours, so nobody in the north is served."""
    south_pole = GroundStationConfig(name="South Pole", latitude_deg=-90, longitude_deg=0)
    bent_pipe = create_backhaul(BackhaulConfig(ground_stations=(south_pole,)), "delta", ORBITS, 8)
    counts = simulate_coverage(*PROBLEM, 20.0, backhaul=bent_pipe)
    assert (counts.coverage_probability_pct == 0).all()

    # At a limit of 5 degrees every user sees several satellites all the time.
    assert find_first_gap(*PROBLEM, 5.0) is None
    gap = find_first_gap(*PROBLEM, 5.0, backhaul=bent_pipe)
    num_visible = simulate_service(*PROBLEM, 5.0).num_visible
    assert gap.time_step == 0
    assert gap.num_in_view == num_visible[gap.ue, 0] > 1
    assert gap.best_elevation_deg > 5

    # At 60 degrees some see none, which comes first, and is the gap that there is without a backhaul.
    assert find_first_gap(*PROBLEM, 60.0, backhaul=bent_pipe) == find_first_gap(*PROBLEM, 60.0)


def test_the_link_budget_follows_the_connected_satellite(tmp_path: Path) -> None:
    preset = quick_preset("default_walker_delta")
    config = replace(preset, backhaul=BackhaulConfig(ground_stations=(SVALBARD,)))
    result, without = simulate(config), simulate(preset)
    has_service = result.service.num_visible > 0
    assert 0 < has_service.mean() < 1
    np.testing.assert_array_equal(np.isnan(result.link.budget.SINR_dB), ~has_service)
    # Where the same satellite serves, every beam disturbs as before: interference comes from all satellites.
    is_same = has_service & (result.service.serving_satellite == without.service.serving_satellite)
    np.testing.assert_array_equal(result.link.budget.SINR_dB[is_same], without.link.budget.SINR_dB[is_same])
    assert is_same.any()

    save_run(result, config, tmp_path / "bent_pipe")
    save_run(without, preset, tmp_path / "users_only")
    run = load_run(tmp_path / "bent_pipe")
    assert run.config == config
    assert run.details["service_requirement"] == "ground_station_in_view"
    assert load_run(tmp_path / "users_only").details["service_requirement"] == "users_only"

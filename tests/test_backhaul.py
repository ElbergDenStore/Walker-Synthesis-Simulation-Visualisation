"""Ground stations and inter-satellite links: each rule by hand and against its twin, and the topologies."""

from collections import Counter
from datetime import UTC, datetime

import numpy as np
import pytest

from walkersim import _core
from walkersim.backhaul import create_backhaul, existing_links, possible_links, satellites_with_backhaul
from walkersim.config import BackhaulConfig, GroundStationConfig, InterSatelliteLinkConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m
from walkersim.geodesy import ecef_to_geodetic, geodetic_to_ecef
from walkersim.propagation import kepler_propagator, walker_delta_orbits, walker_star_orbits_with_seam
from walkersim.reference import backhaul as twin

EPOCH = datetime(2025, 6, 1, tzinfo=UTC)
NO_LIMIT = np.iinfo(np.int32).max
STATIONS = (
    GroundStationConfig(name="Svalbard", latitude_deg=78.2, longitude_deg=15.4),
    GroundStationConfig(
        name="Punta Arenas", latitude_deg=-53.2, longitude_deg=-70.9, height_m=100, min_elevation_deg=25
    ),
)


def kernel_backhaul(
    stations=STATIONS, links=(), min_grazing_altitude_m=80e3, max_range_m=np.inf, max_num_hops=NO_LIMIT
) -> _core.Backhaul:
    return _core.Backhaul(
        latitude_deg=[station.latitude_deg for station in stations],
        longitude_deg=[station.longitude_deg for station in stations],
        height_m=[station.height_m for station in stations],
        min_elevation_deg=[station.min_elevation_deg for station in stations],
        possible_links=np.asarray(links, dtype=np.int32).reshape(-1, 2),
        min_grazing_altitude_m=min_grazing_altitude_m,
        max_range_m=max_range_m,
        max_num_hops=max_num_hops,
    )


def kernel_link_exists(first_m, second_m, min_grazing_altitude_m, max_range_m=np.inf) -> np.ndarray:
    """Return the kernel's answer in the form of the twin: for lines between positions `[link, xyz]`."""
    num_links = len(first_m)
    pairs = np.column_stack([np.arange(num_links), np.arange(num_links) + num_links])
    backhaul = kernel_backhaul((), pairs, min_grazing_altitude_m, max_range_m)
    links = existing_links(np.concatenate([first_m, second_m]), backhaul)
    return np.isin(np.arange(num_links), links[:, 0])


def kernel_seen(satellites_m: np.ndarray, stations) -> np.ndarray:
    return _core.satellites_seen_by_stations(satellites_m, kernel_backhaul(stations))


LINK_RULE = pytest.mark.parametrize(
    "link_exists", [kernel_link_exists, twin.link_exists], ids=["C++ kernel", "numpy twin"]
)
HOP_COUNT = pytest.mark.parametrize(
    "hops_to_gateway", [_core.hops_to_gateway, twin.hops_to_gateway], ids=["C++ kernel", "numpy twin"]
)
STATION_RULE = pytest.mark.parametrize(
    "seen", [kernel_seen, twin.satellites_seen_by_stations], ids=["C++ kernel", "numpy twin"]
)


# Whether a link exists


@LINK_RULE
@pytest.mark.parametrize("latitude_deg", [0.0, 45.0, -45.0, 70.0, 90.0])
@pytest.mark.parametrize("azimuth_deg", [0.0, 90.0])
def test_a_line_is_judged_by_its_lowest_altitude(link_exists, latitude_deg, azimuth_deg) -> None:
    """Through a point at a known altitude, draw the horizontal line: it touches that altitude there."""
    latitude, azimuth = np.radians([latitude_deg, azimuth_deg])
    north = np.array([-np.sin(latitude), 0, np.cos(latitude)])
    along = np.cos(azimuth) * north + np.sin(azimuth) * np.array([0, 1, 0])
    for grazing_altitude_m, exists in ((80_001.0, True), (79_999.0, False)):
        lowest_m = geodetic_to_ecef(latitude_deg, 0.0, grazing_altitude_m)
        ends_m = [(lowest_m + distance_m * along)[None] for distance_m in (-2.0e6, 3.5e6)]
        assert link_exists(*ends_m, 80e3)[0] == exists


@LINK_RULE
def test_only_the_line_between_the_satellites_counts(link_exists) -> None:
    """The straight line through these two hits the Earth, but beyond the lower satellite."""
    low_m = np.array([[EARTH_RADIUS_EQUATOR_m + 500e3, 0, 0]])
    assert link_exists(low_m, 1.2 * low_m, 80e3)[0]
    assert not link_exists(low_m, -low_m, 80e3)[0]
    assert link_exists(low_m, low_m, 80e3)[0]
    assert not link_exists(low_m, 1.2 * low_m, 501e3)[0]


@LINK_RULE
def test_a_link_can_be_too_long(link_exists) -> None:
    first_m, second_m = np.array([[8e6, 0, 0]]), np.array([[8e6, 1e6, 0]])
    assert link_exists(first_m, second_m, 80e3, 1e6)[0]
    assert not link_exists(first_m, second_m, 80e3, 1e6 - 1)[0]


def random_positions(random: np.random.Generator, count: int) -> np.ndarray:
    directions = random.normal(size=(count, 3))
    radius_m = random.uniform(6.8e6, 8.5e6, (count, 1))
    return directions / np.linalg.norm(directions, axis=1, keepdims=True) * radius_m


@pytest.mark.parametrize("min_grazing_altitude_m", [0.0, 80e3, 400e3])
@pytest.mark.parametrize("max_range_m", [np.inf, 5e6])
def test_link_kernel_equals_twin(min_grazing_altitude_m: float, max_range_m: float) -> None:
    random = np.random.default_rng(3)
    ends_m = random_positions(random, 20_000), random_positions(random, 20_000)
    expected = twin.link_exists(*ends_m, min_grazing_altitude_m, max_range_m)
    computed = kernel_link_exists(*ends_m, min_grazing_altitude_m, max_range_m)
    np.testing.assert_array_equal(computed, expected)
    assert 0.03 < expected.mean() < 0.97


def test_the_error_of_the_enlarged_ellipsoid_is_eleven_centimetres() -> None:
    """A line that just passes touches the enlarged ellipsoid, which lies this much below 80 km."""
    parametric = np.linspace(0, np.pi / 2, 2001)
    surface_m = np.stack(
        [
            (EARTH_RADIUS_EQUATOR_m + 80e3) * np.cos(parametric),
            np.zeros_like(parametric),
            (EARTH_RADIUS_POLE_m + 80e3) * np.sin(parametric),
        ],
        axis=-1,
    )
    _, _, height_m = ecef_to_geodetic(surface_m)
    assert height_m.max() < 80e3 + 1e-6
    assert 80e3 - height_m.min() == pytest.approx(0.11, abs=0.005)


# Which satellites a ground station sees


def satellite_at_elevation(station: GroundStationConfig, elevation_deg: float) -> np.ndarray:
    """Return a satellite `[1, xyz]` east of a station, 2000 km away."""
    latitude, longitude = np.radians([station.latitude_deg, station.longitude_deg])
    up = np.array(
        [np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude), np.sin(latitude)]
    )
    east = np.array([-np.sin(longitude), np.cos(longitude), 0])
    direction = np.sin(np.radians(elevation_deg)) * up + np.cos(np.radians(elevation_deg)) * east
    place_m = geodetic_to_ecef(station.latitude_deg, station.longitude_deg, station.height_m)
    return (place_m + 2e6 * direction)[None]


@STATION_RULE
def test_the_limit_of_the_station_decides(seen) -> None:
    svalbard, punta_arenas = STATIONS
    assert svalbard.min_elevation_deg == 10  # the default
    assert seen(satellite_at_elevation(svalbard, 10.001), [svalbard])[0]
    assert not seen(satellite_at_elevation(svalbard, 9.999), [svalbard])[0]
    # The same elevation that is enough for one station is not for another.
    assert not seen(satellite_at_elevation(punta_arenas, 12), [punta_arenas])[0]
    assert seen(satellite_at_elevation(punta_arenas, 25.001), [punta_arenas])[0]
    # One station that sees a satellite is enough.
    assert seen(satellite_at_elevation(svalbard, 12), [punta_arenas, svalbard])[0]


def test_station_kernel_equals_twin() -> None:
    satellites_m = random_positions(np.random.default_rng(5), 20_000)
    expected = twin.satellites_seen_by_stations(satellites_m, STATIONS)
    np.testing.assert_array_equal(kernel_seen(satellites_m, STATIONS), expected)
    assert 100 < expected.sum() < 5000


# Which satellites are connected


@HOP_COUNT
def test_a_ring_with_a_broken_link_is_reached_the_other_way_round(hops_to_gateway) -> None:
    whole_ring = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [0, 5]])
    is_gateway = np.arange(6) == 0
    np.testing.assert_array_equal(hops_to_gateway(whole_ring, is_gateway, NO_LIMIT), [0, 1, 2, 3, 2, 1])

    without_1_2 = np.delete(whole_ring, 1, axis=0)
    np.testing.assert_array_equal(hops_to_gateway(without_1_2, is_gateway, NO_LIMIT), [0, 1, 4, 3, 2, 1])
    np.testing.assert_array_equal(hops_to_gateway(without_1_2, is_gateway, 3), [0, 1, -1, 3, 2, 1])

    also_without_4_5 = np.delete(without_1_2, 3, axis=0)
    np.testing.assert_array_equal(
        hops_to_gateway(also_without_4_5, is_gateway, NO_LIMIT), [0, 1, -1, -1, -1, 1]
    )


@HOP_COUNT
def test_without_a_gateway_or_links_nothing_is_reached(hops_to_gateway) -> None:
    ring = np.array([[0, 1], [1, 2], [0, 2]])
    no_links = np.empty((0, 2), dtype=int)
    np.testing.assert_array_equal(hops_to_gateway(ring, np.zeros(3, bool), NO_LIMIT), [-1, -1, -1])
    np.testing.assert_array_equal(
        hops_to_gateway(no_links, np.array([False, True, False]), NO_LIMIT), [-1, 0, -1]
    )


@pytest.mark.parametrize("max_num_hops", [1, 3, NO_LIMIT])
def test_hop_kernel_equals_twin_on_random_networks(max_num_hops: int) -> None:
    random = np.random.default_rng(7)
    for _ in range(100):
        links = random.integers(0, 40, (random.integers(1, 60), 2))
        is_gateway = random.random(40) < 0.1
        np.testing.assert_array_equal(
            _core.hops_to_gateway(links, is_gateway, max_num_hops),
            twin.hops_to_gateway(links, is_gateway, max_num_hops),
        )


@pytest.mark.parametrize("topology", ["grid", "all_in_view"])
@pytest.mark.parametrize(("max_range_m", "max_num_hops"), [(np.inf, NO_LIMIT), (6e6, NO_LIMIT), (np.inf, 2)])
def test_the_whole_rule_equals_its_twin(topology: str, max_range_m: float, max_num_hops: int) -> None:
    orbits = walker_delta_orbits(1000e3, 76.0, 5, 8, 2)
    links = possible_links(topology, "delta", orbits, 5)
    station = STATIONS[1:]  # sometimes sees no satellite at all
    backhaul = kernel_backhaul(station, links, max_range_m=max_range_m, max_num_hops=max_num_hops)
    num_connected = []
    for satellites_m in kepler_propagator(orbits, EPOCH).positions_ecef(np.arange(0, 86400, 600.0)):
        expected = twin.satellites_with_backhaul(
            satellites_m, station, links, 80e3, max_range_m, max_num_hops
        )
        np.testing.assert_array_equal(satellites_with_backhaul(satellites_m, backhaul), expected)
        num_connected.append(expected.sum())
    assert min(num_connected) < 40
    assert max(num_connected) > 5


def test_links_to_satellites_that_do_not_exist_are_refused() -> None:
    with pytest.raises(ValueError, match="link to satellite 3, but the constellation has 3 satellites"):
        satellites_with_backhaul(np.full((3, 3), 7e6), kernel_backhaul(links=[[0, 3]]))


# The topologies


def mean_squared_distances(orbits) -> np.ndarray:
    """Return the mean over one orbit of every pair's squared distance, `[satellite, satellite]`."""
    period_s = 2 * np.pi * np.sqrt(orbits[0].radius_m ** 3 / 3.986004418e14)
    times_s = np.arange(64) / 64 * period_s
    positions_m = _core.KeplerCpu(orbits, _core.UniformRotation(0.0, 0.0)).positions_inertial(times_s)
    differences_m = positions_m[:, :, None, :] - positions_m[:, None, :, :]
    return np.sum(differences_m**2, axis=-1).mean(axis=0)


@pytest.mark.parametrize("shape", [(4, 14, 2), (5, 13, 3), (7, 8, 6), (3, 9, 0), (12, 5, 11)])
@pytest.mark.parametrize("inclination_deg", [50.0, 76.6, 100.0])
def test_grid_partners_are_the_nearest_in_the_next_plane(shape, inclination_deg: float) -> None:
    num_planes, sats_per_plane, phasing = shape
    orbits = walker_delta_orbits(1000e3, inclination_deg, num_planes, sats_per_plane, phasing)
    links = possible_links("grid", "delta", orbits, num_planes)
    # Two links in the plane and one to each side: half of four per satellite.
    assert len(links) == 2 * len(orbits)
    assert set(Counter(links.ravel().tolist()).values()) == {4}

    distances_m2 = mean_squared_distances(orbits)
    plane, slot = np.divmod(links, sats_per_plane)
    is_in_plane = plane[:, 0] == plane[:, 1]
    assert is_in_plane.sum() == len(orbits)
    slot_steps = (slot[is_in_plane, 1] - slot[is_in_plane, 0]) % sats_per_plane
    assert set(slot_steps.tolist()) == {1, sats_per_plane - 1}
    for first, second in links[~is_in_plane]:
        plane_of_second = second // sats_per_plane * sats_per_plane
        candidates_m2 = distances_m2[first, plane_of_second : plane_of_second + sats_per_plane]
        assert distances_m2[first, second] == pytest.approx(candidates_m2.min(), rel=1e-9)


def test_a_star_has_no_links_across_its_seam_unless_asked() -> None:
    num_planes, sats_per_plane = 5, 11
    orbits = walker_star_orbits_with_seam(1000e3, 90.0, num_planes, sats_per_plane, 0.7)
    grid = possible_links("grid", "star", orbits, num_planes)
    assert len(grid) == len(orbits) + (num_planes - 1) * sats_per_plane
    assert np.diff(grid // sats_per_plane, axis=1).max() == 1  # from a plane to itself or to the next

    with_seam = possible_links("grid_and_seam", "star", orbits, num_planes)
    planes = with_seam // sats_per_plane
    is_across = (planes[:, 0] == 0) & (planes[:, 1] == num_planes - 1)
    assert is_across.sum() == sats_per_plane**2
    np.testing.assert_array_equal(with_seam[~is_across], grid)


def test_all_in_view_is_every_pair_once() -> None:
    links = possible_links("all_in_view", "delta", walker_delta_orbits(1000e3, 76.0, 3, 4, 1), 3)
    assert len(links) == len({tuple(link) for link in links.tolist()}) == 12 * 11 / 2
    assert (links[:, 0] < links[:, 1]).all()


@pytest.mark.parametrize("topology", ["grid", "grid_and_seam"])
@pytest.mark.parametrize("kind", ["delta", "star"])
@pytest.mark.parametrize(("shape", "num_links"), [((1, 1), 0), ((1, 2), 1), ((1, 6), 6)])
def test_a_small_constellation_has_no_link_twice_or_to_itself(topology, kind, shape, num_links) -> None:
    orbits = walker_delta_orbits(1000e3, 76.0, *shape, 0)
    assert len(possible_links(topology, kind, orbits, shape[0])) == num_links


def test_satellites_of_a_plane_link_over_80_km_only_from_seven_per_plane_on() -> None:
    """Neighbours 60 degrees apart see each other through (a + 1000 km) cos(30) - a = 11 km."""
    for sats_per_plane, exist in ((6, False), (7, True)):
        orbits = walker_delta_orbits(1000e3, 0.0, 1, sats_per_plane, 0)
        config = BackhaulConfig(ground_stations=STATIONS, inter_satellite_links=InterSatelliteLinkConfig())
        satellites_m = kepler_propagator(orbits, EPOCH).positions_ecef(np.zeros(1))[0]
        links = existing_links(satellites_m, create_backhaul(config, "delta", orbits, 1))
        assert len(links) == (sats_per_plane if exist else 0)

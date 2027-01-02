"""The closer look at a design, against the exact check on circles and at gaps that the stages do not see."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.closer_look import _what_shows_the_whole_pattern, look_closer
from walkersim.synthesis.stages import check_stage, draw_start_times, stages_of


def only(config: SynthesisConfig, num_planes: int, sats_per_plane: int, inclination_deg: float, **more):  # noqa: ANN201
    """Return the configuration of a sampled search of one inclination, and its candidates."""
    inclination = EvenlySpaced(first=inclination_deg, last=inclination_deg, count=1)
    config = replace(
        config,
        verification="sampled",
        num_planes_range=(num_planes, num_planes),
        sats_per_plane_range=(sats_per_plane, sats_per_plane),
        inclination_deg=inclination,
        **more,
    )
    return config, candidate_grid(config)


NORTH = replace(load_preset("regional_delta"), orbit_heights_km=(1000.0,))


@pytest.mark.parametrize(
    ("num_planes", "sats_per_plane", "phasing", "inclination_deg"),
    [(4, 14, 2, 76.9), (4, 14, 2, 76.0), (8, 7, 4, 77.0), (4, 13, 2, 76.3), (1, 30, 0, 80.0)],
)
def test_on_circles_it_finds_the_lowest_elevation_that_is_proven(
    num_planes: int, sats_per_plane: int, phasing: int, inclination_deg: float
) -> None:
    # No gap ends the look with a limit below everything.
    config, grid = only(NORTH, num_planes, sats_per_plane, inclination_deg)
    candidate = grid[phasing]
    verdict = check_exactly(design_of(config, 1000e3, candidate), zone_of(config), 1e-5)
    lowest = look_closer(replace(config, min_elevation_deg=0.0), 1000e3, candidate)
    if verdict.best_elevation_deg < 0:
        assert lowest.elevation_deg < 0  # where it ends
    else:
        assert lowest.elevation_deg == pytest.approx(verdict.best_elevation_deg, abs=2e-3)


def test_it_sees_the_gaps_that_the_steps_of_the_long_stage_jump_over() -> None:
    """110 satellites in 10 planes from 800 km, whose pattern repeats after 550 s. Looked at every 660, they
    seemed enough between 40 and 60 degrees south."""
    config, grid = only(
        NORTH,
        10,
        11,
        54.625,
        propagator="sgp4",
        latitude_range_deg=(-60.0, -40.0),
        min_elevation_deg=25.0,
        longitude_range_deg=(-180.0, 180.0),
        moment_layout="even",
    )
    last = stages_of(config)[-1]
    for start_time_utc in draw_start_times(config, 0, 3):
        assert check_stage(config, 800e3, grid[0], last, start_time_utc, None).passed
        at_random = replace(config, moment_layout="random")
        assert not check_stage(at_random, 800e3, grid[0], last, start_time_utc, None).passed

    lowest = look_closer(config, 800e3, grid[0])
    assert lowest.elevation_deg < 25
    # It is no matter of the start: looked at from another day on, the gap is there too.
    later = replace(config, start_time_utc=datetime(2029, 2, 3, tzinfo=UTC) + timedelta(hours=7))
    assert look_closer(later, 800e3, grid[0]).elevation_deg < 25
    everything = look_closer(replace(config, min_elevation_deg=0.0), 800e3, grid[0])
    assert everything.elevation_deg == pytest.approx(24.4427, abs=1e-3)
    assert everything.latitude_deg == pytest.approx(-41.535, abs=0.01)


@pytest.mark.parametrize("region_deg", [(-180.0, 180.0), (10.0, 14.0), (10.0, 60.0)])
@pytest.mark.parametrize(
    ("num_planes", "sats_per_plane", "phasing"), [(4, 14, 2), (10, 11, 5), (8, 7, 4), (3, 13, 0), (1, 30, 0)]
)
def test_the_longitudes_and_moments_show_the_whole_pattern(
    region_deg: tuple[float, float], num_planes: int, sats_per_plane: int, phasing: int
) -> None:
    """Random places of the pattern at random stages of its repeat: each has a place that stands for it among
    what is looked at. From one plane to the next, the stage changes by F / P of a repeat."""
    config, _ = only(NORTH, num_planes, sats_per_plane, 60.0, longitude_range_deg=region_deg)
    earth_turn_deg = 360 / 1436 * 105 / sats_per_plane  # an orbit from 1000 km takes 105 minutes
    (west_deg, east_deg), num_repeats = _what_shows_the_whole_pattern(config, num_planes, earth_turn_deg)
    assert region_deg[0] <= west_deg < east_deg <= region_deg[1]

    random = np.random.default_rng(0)
    place_deg, stage = random.uniform(0, 360, 20_000), random.uniform(0, 1, 20_000)
    is_seen = np.zeros(20_000, dtype=bool)
    for plane in range(num_planes):
        for repeat in range(num_repeats):
            time = (stage + plane * phasing / num_planes) % 1 + repeat
            longitude_deg = place_deg + plane * 360 / num_planes - earth_turn_deg * time
            is_seen |= (longitude_deg - west_deg) % 360 <= east_deg - west_deg
    assert is_seen.all()


def test_it_finds_a_low_point_that_the_turn_of_the_earth_hides_beside_the_first_plane_distance() -> None:
    config, grid = only(NORTH, 8, 9, 59.2, latitude_range_deg=(10.0, 14.0), min_elevation_deg=0.0)
    verdict = check_exactly(design_of(config, 1000e3, grid[4]), zone_of(config), 1e-5)
    lowest = look_closer(config, 1000e3, grid[4])
    assert lowest.elevation_deg == pytest.approx(verdict.best_elevation_deg, abs=0.01)


def test_a_part_of_the_longitudes_sees_the_same_lowest_point_from_any_hour() -> None:
    """A region sees another part of the pattern at each repeat, and all of it within a day."""
    everywhere, grid = only(NORTH, 8, 7, 77.0, min_elevation_deg=0.0)
    lowest_deg = look_closer(everywhere, 1000e3, grid[4]).elevation_deg
    for hours in (0, 3):
        start = everywhere.start_time_utc + timedelta(hours=hours)
        region = replace(everywhere, longitude_range_deg=(10.0, 14.0), start_time_utc=start)
        found = look_closer(region, 1000e3, grid[4])
        assert found.elevation_deg == pytest.approx(lowest_deg, abs=2e-3)
        assert 10 <= found.longitude_deg <= 14


def test_it_stays_in_the_region() -> None:
    config, grid = only(NORTH, 4, 13, 76.3, longitude_range_deg=(10.0, 12.0))
    lowest = look_closer(replace(config, min_elevation_deg=0.0), 1000e3, grid[2])
    south_deg, north_deg = config.latitude_range_deg
    assert south_deg <= lowest.latitude_deg <= north_deg and 10 <= lowest.longitude_deg <= 12
    single_line, grid = only(NORTH, 4, 13, 76.3, latitude_range_deg=(60.0, 60.0))
    assert look_closer(single_line, 1000e3, grid[2]).latitude_deg == 60
    assert np.isfinite(lowest.seconds_since_start) and lowest.seconds_since_start >= 0

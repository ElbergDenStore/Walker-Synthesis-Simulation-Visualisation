"""Deciding all inclinations of a layout together gives what an exact check of each one gives."""

from dataclasses import replace
from datetime import UTC

import numpy as np
import pytest

from walkersim.config import EvenlySpaced, SynthesisConfig, load_preset
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.geodesy import ecef_to_geodetic
from walkersim.propagation import kepler_propagator
from walkersim.synthesis import layout_evaluation
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.evaluation import UNDECIDED, Evaluation, Rejection
from walkersim.synthesis.exact_evaluation import MARGIN_TOLERANCE_deg, evaluate_exactly, rejection_of
from walkersim.synthesis.layout_evaluation import evaluate_layout, is_clearly_below, layouts_of
from walkersim.synthesis.outcomes import outcomes_of
from walkersim.synthesis.rejections import NOT_REJECTED, rejection_table

ARCTIC = replace(
    load_preset("regional_delta"), inclination_deg=EvenlySpaced(first=60, last=90, count=31), min_num_sats=0
)
EQUATORIAL = replace(
    load_preset("global_delta"), inclination_deg=EvenlySpaced(first=0, last=60, count=31), min_num_sats=0
)


@pytest.mark.parametrize(
    ("config", "orbit_height_m", "planes", "sats_per_plane"),
    [(ARCTIC, 1200e3, 7, 6), (ARCTIC, 1000e3, 4, 14), (EQUATORIAL, 1500e3, 6, 9)],
)
def test_the_verdicts_and_margins_equal_a_check_of_each_candidate(
    config, orbit_height_m: float, planes: int, sats_per_plane: int
) -> None:
    config = replace(
        config, num_planes_range=(planes, planes), sats_per_plane_range=(sats_per_plane, sats_per_plane)
    )
    layouts = layouts_of(config, candidate_grid(config))
    assert [len(layout) for layout in layouts] == [31] * planes
    num_covering = 0
    for layout in layouts:
        together = evaluate_layout(config, orbit_height_m, layout)
        each = outcomes_of([evaluate_exactly(config, orbit_height_m, candidate) for candidate in layout])
        np.testing.assert_array_equal(together.rejections["stage"], each.rejections["stage"])
        np.testing.assert_allclose(together.margin_deg, each.margin_deg, atol=MARGIN_TOLERANCE_deg)
        is_rejected = together.rejections["stage"] == 0
        assert (together.rejections["best_elevation_deg"][is_rejected] < config.min_elevation_deg).all()
        assert (together.num_samples > 0).all()
        num_covering += np.count_nonzero(together.rejections["stage"] == NOT_REJECTED)
    assert 0 < num_covering < 31 * planes


def test_a_gap_too_shallow_to_be_certain_does_not_reject_the_others(monkeypatch) -> None:
    """Every other inclination must then get a check of its own."""
    config = replace(ARCTIC, num_planes_range=(2, 2), sats_per_plane_range=(3, 3))
    layout = layouts_of(config, candidate_grid(config))[0]
    checked = []

    def check(config, orbit_height_m, candidate):
        checked.append(float(candidate["inclination_deg"]))
        return evaluate_exactly(config, orbit_height_m, candidate)

    monkeypatch.setattr(layout_evaluation, "evaluate_exactly", check)
    evaluate_layout(config, 800e3, layout)
    assert len(checked) == 1
    checked.clear()
    just_below = config.min_elevation_deg - 1e-7
    monkeypatch.setattr(
        layout_evaluation._core,
        "best_elevations_deg",
        lambda orbits, inclinations, *place: np.full(len(inclinations), just_below),
    )
    evaluate_layout(config, 800e3, layout)
    assert sorted(checked) == layout["inclination_deg"].tolist()


def test_each_inclination_of_a_star_is_a_layout_of_its_own() -> None:
    config = replace(
        load_preset("star"),
        num_planes_range=(6, 7),
        sats_per_plane_range=(8, 8),
        inclination_deg=EvenlySpaced(first=85, last=90, count=3),
    )
    grid = candidate_grid(config)
    assert [len(layout) for layout in layouts_of(config, grid)] == [1] * len(grid)


UNDECIDED_MIDDLES = [
    # The referee's example first: planes, satellites per plane, inclinations, phasing, height, band.
    ((6, 6), (12, 12), (20, 40), 3, 684.7e3, (0.0, 30.0)),
    ((4, 4), (11, 11), (70, 80), 1, 1100e3, (54.6, 83.7)),
    ((5, 5), (9, 9), (40, 60), 2, 900e3, (40.0, 41.0)),
]


@pytest.fixture(scope="module")
def layouts_with_an_undecided_middle() -> list:
    """Layouts whose limit is the lowest elevation of the middle design, so that its margin is 0 to within
    rounding."""
    found = []
    for planes, sats_per_plane, inclinations_deg, phasing, orbit_height_m, band_deg in UNDECIDED_MIDDLES:
        config = replace(
            ARCTIC,
            num_planes_range=planes,
            sats_per_plane_range=sats_per_plane,
            inclination_deg=EvenlySpaced(first=inclinations_deg[0], last=inclinations_deg[1], count=11),
            latitude_range_deg=band_deg,
            min_elevation_deg=0,
        )
        layout = layouts_of(config, candidate_grid(config))[phasing]
        for _ in range(3):
            middle = design_of(config, orbit_height_m, layout[5])
            lowest_deg = check_exactly(middle, zone_of(config), 1e-9).best_elevation_deg
            config = replace(config, min_elevation_deg=lowest_deg - 4e-8)
        assert evaluate_exactly(config, orbit_height_m, layout[5]).rejection.stage == UNDECIDED
        found.append((config, orbit_height_m, layout))
    return found


def test_an_undecided_middle_does_not_make_the_others_undecided(layouts_with_an_undecided_middle) -> None:
    """They get what a check of their own finds: at this place many have a gap that the simulation sees."""
    num_seen_beside_the_middle = 0
    for config, orbit_height_m, layout in layouts_with_an_undecided_middle:
        outcomes = evaluate_layout(config, orbit_height_m, layout)
        alone = outcomes_of([evaluate_exactly(config, orbit_height_m, candidate) for candidate in layout])
        np.testing.assert_array_equal(outcomes.rejections["stage"], alone.rejections["stage"])
        assert outcomes.rejections["stage"][5] == UNDECIDED

        of_middle = outcomes.rejections[5]
        is_same_place = outcomes.rejections["latitude_deg"] == of_middle["latitude_deg"]
        is_same_place &= outcomes.rejections["longitude_deg"] == of_middle["longitude_deg"]
        num_seen_beside_the_middle += np.count_nonzero(is_same_place) - 1
        for candidate, rejection in zip(layout, outcomes.rejections, strict=True):
            if rejection["stage"] == 0:
                assert_seen_on_record(config, orbit_height_m, candidate, rejection)
    assert num_seen_beside_the_middle > 0


def assert_seen_on_record(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, rejection: np.void
) -> None:
    """Simulate the place and time on record: no satellite reaches the limit, and the highest stands as high
    as the record says."""
    best_deg = rejection["best_elevation_deg"]
    assert best_deg < config.min_elevation_deg
    assert coverage_on_record_pct(config, orbit_height_m, candidate, rejection) == 0
    for limit_deg, expected_pct in ((best_deg + 1e-9, 0), (best_deg - 1e-9, 100)):
        at_limit = replace(config, min_elevation_deg=limit_deg)
        assert coverage_on_record_pct(at_limit, orbit_height_m, candidate, rejection) == expected_pct


def coverage_on_record_pct(
    config: SynthesisConfig, orbit_height_m: float, candidate: np.void, rejection: np.void
) -> float:
    """Return 0 or 100: whether a user at the place and time on record sees a satellite."""
    orbits = design_of(config, orbit_height_m, candidate).orbits(zone_of(config))
    place = [[rejection[name]] for name in ("latitude_deg", "longitude_deg", "seconds_since_start")]
    return simulate_coverage(
        kepler_propagator(orbits, config.start_time_utc), *place, config.min_elevation_deg
    ).worst_coverage_pct


def test_a_shallow_gap_is_a_gap_at_the_time_on_record(layouts_with_an_undecided_middle) -> None:
    """In the millisecond to which `time_utc` is cut, a gap of 5e-8 degrees can close."""
    has_closed = []
    for config, orbit_height_m, layout in layouts_with_an_undecided_middle:
        middle = design_of(config, orbit_height_m, layout[5])
        lowest_deg = check_exactly(middle, zone_of(config), 1e-9).best_elevation_deg
        config = replace(config, min_elevation_deg=lowest_deg + 5e-8)
        gap = rejection_of(zone_of(config), middle, check_exactly(middle, zone_of(config), 1e-9))
        (row,) = rejection_table([Evaluation(gap, [np.nan], [1], [0.0])])
        assert row["stage"] == 0
        assert_seen_on_record(config, orbit_height_m, layout[5], row)

        row["seconds_since_start"] = (
            row["time_utc"].item().replace(tzinfo=UTC) - config.start_time_utc
        ).total_seconds()
        has_closed.append(coverage_on_record_pct(config, orbit_height_m, layout[5], row) == 100)
    assert any(has_closed)


def test_near_the_zenith_a_satellite_on_the_limit_is_not_taken_for_a_gap(monkeypatch) -> None:
    """There the arcsine turns one rounding of a sine into 1e-6 degrees, which must not reject a candidate."""
    limit_deg = 90 - 1e-7
    config = replace(
        EQUATORIAL,
        min_elevation_deg=limit_deg,
        num_planes_range=(1, 1),
        sats_per_plane_range=(3, 3),
        inclination_deg=EvenlySpaced(first=50, last=40, count=2),
    )
    (layout,) = layouts_of(config, candidate_grid(config))
    overhead, middle = layout
    propagator = kepler_propagator(
        design_of(config, 1200e3, overhead).orbits(zone_of(config)), config.start_time_utc
    )
    for seconds in np.linspace(0, 5000, 100):
        latitude_deg, longitude_deg, _ = ecef_to_geodetic(propagator.positions_ecef([seconds])[0, 0])
        below = Rejection(
            stage=0,
            start_time=0,
            num_samples=1,
            start_time_utc=config.start_time_utc,
            seconds_since_start=seconds,
            latitude_deg=float(latitude_deg),
            longitude_deg=float(longitude_deg),
            best_elevation_deg=0.0,
            num_in_view=0,
        )
        checked = []

        def check(config, orbit_height_m, candidate, below=below, checked=checked):
            checked.append(candidate["index"])
            return Evaluation(below, [np.nan], [1], [0.0])

        monkeypatch.setattr(layout_evaluation, "evaluate_exactly", check)
        evaluate_layout(config, 1200e3, layout)
        assert checked == [middle["index"], overhead["index"]]


@pytest.mark.parametrize("limit_deg", [20.0, 89.0, 89.99, 89.99999, 90 - 1e-9])
def test_a_clear_gap_is_clear_whatever_the_limit(limit_deg: float) -> None:
    """The simulation's sine may be off by the roundings counted, and the gap must still be one."""
    sine = np.sin(np.radians(limit_deg)) - 2.0**-53 * np.arange(33)
    assert not is_clearly_below(np.degrees(np.arcsin(sine)), limit_deg).any()
    assert not is_clearly_below(np.array([limit_deg - 0.9e-6]), limit_deg).any()
    assert is_clearly_below(np.array([limit_deg - 1.1e-5]), limit_deg).all()


def test_at_a_limit_near_the_zenith_every_gap_on_record_is_seen() -> None:
    config = replace(ARCTIC, min_elevation_deg=89.99, num_planes_range=(3, 3), sats_per_plane_range=(8, 8))
    for layout in layouts_of(config, candidate_grid(config)):
        outcomes = evaluate_layout(config, 1000e3, layout)
        assert (outcomes.rejections["stage"] == 0).all()
        for candidate, rejection in zip(layout, outcomes.rejections, strict=True):
            assert_seen_on_record(config, 1000e3, candidate, rejection)

"""The search for the smallest constellation that keeps at least k satellites in view of every place."""

import json
import logging
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.exact_coverage.several_satellites import Delta, lowest_elevation
from tests.plotting.test_viewer import needs_opengl  # noqa: F401 (a fixture)
from walkersim.cli import main as walkersim_main
from walkersim.config import EvenlySpaced, SynthesisConfig, load_config, load_preset, save_config
from walkersim.coverage import simulate_coverage
from walkersim.propagation import kepler_propagator
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.exact_evaluation import MARGIN_TOLERANCE_deg, evaluate_exactly
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.layout_evaluation import evaluate_layout, layouts_of
from walkersim.synthesis.outcomes import outcomes_of
from walkersim.synthesis.sweep import sweep
from walkersim.synthesis.sweep_files import read_sweep

TWICE = replace(
    load_preset("regional_delta"),
    min_satellites_in_view=2,
    min_num_sats=0,
    target_num_candidates=1,
    num_planes_range=(2, 25),
    sats_per_plane_range=(2, 20),
    inclination_deg=EvenlySpaced(first=68, last=80, count=13),
)
EXAMPLE = Path(__file__).parents[2] / "configs/double_coverage.toml"


def test_the_verdicts_and_margins_equal_a_check_of_each_candidate() -> None:
    config = replace(TWICE, num_planes_range=(25, 25), sats_per_plane_range=(4, 4))
    num_covering = 0
    for layout in layouts_of(config, candidate_grid(config))[14:20]:
        together = evaluate_layout(config, 1000e3, layout)
        each = outcomes_of([evaluate_exactly(config, 1000e3, candidate) for candidate in layout])
        np.testing.assert_array_equal(together.rejections["stage"], each.rejections["stage"])
        np.testing.assert_allclose(together.margin_deg, each.margin_deg, atol=MARGIN_TOLERANCE_deg)
        num_covering += np.count_nonzero(np.isfinite(together.margin_deg))
    assert num_covering > 0


def test_the_simulation_counts_fewer_than_k_satellites_at_every_gap_on_record() -> None:
    config = replace(TWICE, min_satellites_in_view=3, num_planes_range=(5, 7), sats_per_plane_range=(1, 9))
    result = gridsearch(config, 1000e3)
    assert (result.rejections["stage"] == 0).all() and len(result.candidates) > 1000
    sees_some = 0
    for candidate, rejection in zip(result.candidates[::7], result.rejections[::7], strict=True):
        propagator = kepler_propagator(
            design_of(config, 1000e3, candidate).orbits(zone_of(config)), config.start_time_utc
        )
        place = [[rejection[name]] for name in ("latitude_deg", "longitude_deg", "seconds_since_start")]
        limits_deg = (config.min_elevation_deg, *(rejection["best_elevation_deg"] + d for d in (1e-9, -1e-9)))
        at_limit, above, below = (
            int(simulate_coverage(propagator, *place, limit_deg).min_visible_satellites[0])
            for limit_deg in limits_deg
        )
        assert at_limit < 3 and (above, below) == (2, 3)
        sees_some += at_limit > 0
    assert sees_some > 0


@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("twice")
    sweep(replace(TWICE, orbit_heights_km=(1200.0, 1000.0)), path)
    return path


def test_the_smallest_design_is_confirmed_by_brute_force(folder: Path) -> None:
    for altitude in read_sweep(folder).altitudes:
        found = altitude.selected
        delta = Delta(
            altitude.orbit_height_km * 1e3,
            found.inclination_deg,
            found.num_planes,
            found.sats_per_plane,
            int(found.phasing),
        )
        lowest_deg, _ = lowest_elevation(delta, TWICE.latitude_range_deg, rank=2)
        assert lowest_deg >= TWICE.min_elevation_deg
        # It is only just enough: with a third satellite, or higher up in the sky, it would not be.
        assert lowest_deg < TWICE.min_elevation_deg + 3
        assert lowest_elevation(delta, TWICE.latitude_range_deg, rank=3)[0] < TWICE.min_elevation_deg


def test_two_satellites_take_a_larger_constellation_than_one_at_every_height(folder: Path) -> None:
    once = replace(TWICE, min_satellites_in_view=1)
    for altitude in read_sweep(folder).altitudes:
        smallest = gridsearch(once, altitude.orbit_height_km * 1e3).passing["num_sats"][0]
        assert altitude.selected.num_sats > smallest


def test_a_gap_at_one_height_is_a_gap_below_for_two_satellites_as_well(folder: Path) -> None:
    """The sweep leaves out below what failed above. A search of the whole grid finds the same."""
    lowest = read_sweep(folder).altitudes[-1]
    alone = gridsearch(TWICE, lowest.orbit_height_km * 1e3)
    assert alone.passing["index"].tolist() == [design.index for design in lowest.passing]


def test_the_street_of_coverage_formula_is_left_out_because_it_is_for_one_satellite(folder: Path) -> None:
    assert "walker_star_analytical" not in (folder / "optimal_constellations.csv").read_text(encoding="utf-8")


def test_the_words_say_how_many_satellites(tmp_path: Path, capsys, caplog) -> None:
    config = replace(TWICE, orbit_heights_km=(1200.0,), num_planes_range=(9, 11), sats_per_plane_range=(6, 8))
    save_config(config, tmp_path / "twice.toml")
    assert load_config(tmp_path / "twice.toml") == config
    out = tmp_path / "out"
    arguments = ["synthesize", "numerical", str(tmp_path / "twice.toml"), "--output", str(out)]
    with caplog.at_level(logging.INFO, logger="walkersim"):
        assert walkersim_main(arguments) == 0
    assert "at least 2 satellites at or above 20 degrees" in caplog.text
    printed = capsys.readouterr().out
    assert "always has at least 2 satellites in view" in printed

    explain = ["synthesize", "explain", str(out), "--planes", "9", "--sats-per-plane", "6"]
    explain += ["--phasing", "0", "--inclination-deg", "70"]
    assert walkersim_main(explain) == 0
    text = capsys.readouterr().out
    assert "had fewer than 2 satellites: the second highest stood at" in text
    assert "in which nobody had 2 satellites" in text


@pytest.mark.usefixtures("needs_opengl")
def test_the_picture_of_a_gap_shows_who_has_fewer_than_two(tmp_path: Path) -> None:
    config = replace(TWICE, orbit_heights_km=(1200.0,))
    save_config(config, tmp_path / "config.toml")
    design = ["--planes", "9", "--sats-per-plane", "6", "--phasing", "0", "--inclination-deg", "70"]
    path = tmp_path / "gap.png"
    assert walkersim_main(["synthesize", "explain", str(tmp_path), *design, "--draw", str(path)]) == 0
    sidecar = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert sidecar["config"]["view"]["min_satellites_in_view"] == 2


def test_a_covering_design_is_explained_by_its_second_highest_satellite(folder: Path, capsys) -> None:
    found = read_sweep(folder).altitudes[0].selected
    design = ["--planes", str(found.num_planes), "--sats-per-plane", str(found.sats_per_plane)]
    design += ["--phasing", f"{found.phasing:g}", "--inclination-deg", str(found.inclination_deg)]
    assert walkersim_main(["synthesize", "explain", str(folder), "--orbit-height-km", "1200", *design]) == 0
    assert "where the second highest satellite stands at" in capsys.readouterr().out


def test_a_sampled_search_refuses_more_than_one_satellite() -> None:
    with pytest.raises(ValueError, match='"exact" would do'):
        replace(TWICE, verification="sampled")


@pytest.mark.parametrize("number", [0, 21, 1.5])
def test_a_number_of_satellites_without_a_meaning_is_refused(number) -> None:
    with pytest.raises(
        ValueError, match="min_satellites_in_view is .*, expected a whole number from 1 to 20"
    ):
        replace(TWICE, min_satellites_in_view=number)


def test_a_folder_of_a_search_for_one_satellite_is_not_continued_with_two(folder: Path) -> None:
    one = replace(TWICE, orbit_heights_km=(1200.0, 1000.0), min_satellites_in_view=1)
    with pytest.raises(ValueError, match="another min_satellites_in_view"):
        sweep(one, folder)


def test_the_example_is_for_two_satellites_and_the_default_is_one() -> None:
    assert load_config(EXAMPLE).min_satellites_in_view == 2
    assert SynthesisConfig.min_satellites_in_view == 1

"""The search that decides coverage exactly: it finds the gaps that sampling misses, and says what it has
proven."""

import json
import logging
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.cli import main as walkersim_main
from walkersim.config import (
    BackhaulConfig,
    EvenlySpaced,
    GroundStationConfig,
    StageConfig,
    SynthesisConfig,
    load_preset,
    save_config,
)
from walkersim.coverage import simulate_coverage
from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.propagation import create_propagator
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.exact_evaluation import evaluate_exactly
from walkersim.synthesis.explain import find_candidate
from walkersim.synthesis.explanation import explain_design
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.passing_designs import PassingDesign
from walkersim.synthesis.rejections import describe_size
from walkersim.synthesis.sampled_evaluation import evaluate_by_sampling
from walkersim.synthesis.stages import stages_of
from walkersim.synthesis.sweep import candidates_left, sweep
from walkersim.synthesis.sweep_files import read_sweep

PRESET = load_preset("regional_delta")
ORBIT_HEIGHT_m = 1200e3

# 60 candidates of 36, 42 and 49 satellites, some of which cover.
SMALL_SEARCH = replace(
    PRESET,
    num_planes_range=(6, 7),
    sats_per_plane_range=(6, 7),
    inclination_deg=EvenlySpaced(first=71, last=73, count=5),
    target_num_candidates=1000,
)


def test_only_sampled_users_in_rows_accept_a_design_with_a_gap_between_two_rows() -> None:
    """The design that the sampled sweep once stored for 520 km. Its gap is 0.2 degrees of latitude high."""
    candidate = find_candidate(PRESET, 17, 9, 77.18, 9)
    in_rows = replace(PRESET, verification="sampled", user_layout="equal_area")
    on_a_spiral = replace(PRESET, verification="sampled")
    outcomes = [
        evaluate_by_sampling(config, 520e3, stages_of(config), candidate, num_threads=2)
        for config in (in_rows, on_a_spiral)
    ]
    assert outcomes[0].rejection is None
    assert outcomes[1].rejection is not None
    exact = evaluate_exactly(PRESET, 520e3, candidate)
    assert exact.rejection is not None and exact.margin_deg is None


def test_the_search_equals_a_check_of_every_candidate_for_any_number_of_processors() -> None:
    results = [gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m, num_threads=number) for number in (1, 2, 4)]
    first = results[0]
    assert first.stage_names == ("exact",)
    assert len(first.candidates) == len(candidate_grid(SMALL_SEARCH))
    for candidate, is_passing, margin_deg in zip(
        first.candidates, first.is_passing, first.margin_deg, strict=True
    ):
        verdict = check_exactly(design_of(SMALL_SEARCH, ORBIT_HEIGHT_m, candidate), zone_of(SMALL_SEARCH))
        assert is_passing == verdict.is_covered
        assert np.isnan(margin_deg) == verdict.has_gap
        if is_passing:
            assert margin_deg == pytest.approx(verdict.lowest_margin_deg, abs=1.1e-3)
    assert 0 < first.is_passing.sum() < len(first.candidates)
    for other in results[1:]:
        assert other.sizes == first.sizes
        for name in ("candidates", "rejections", "margin_deg", "num_samples"):
            assert getattr(other, name).tobytes() == getattr(first, name).tobytes()


def test_the_simulation_sees_every_gap_on_record() -> None:
    result = gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m)
    rejected = ~result.is_passing
    for candidate, rejection in zip(result.candidates[rejected], result.rejections[rejected], strict=True):
        orbits = design_of(SMALL_SEARCH, ORBIT_HEIGHT_m, candidate).orbits(zone_of(SMALL_SEARCH))
        propagator = create_propagator("kepler", orbits, SMALL_SEARCH.start_time_utc)
        place = [[rejection[name]] for name in ("latitude_deg", "longitude_deg", "seconds_since_start")]
        best_deg = rejection["best_elevation_deg"]
        assert best_deg < 20
        assert simulate_coverage(propagator, *place, best_deg + 1e-9).worst_coverage_pct == 0
        assert simulate_coverage(propagator, *place, best_deg - 1e-9).worst_coverage_pct == 100


@pytest.fixture(scope="module")
def without_margin() -> SynthesisConfig:
    """A search of 4 x 14 at 1000 km whose minimum elevation leaves one of its designs a margin of 0.

    More exactly 1e-8 to 5e-8 degrees: less than the search resolves (1e-7), and more than rounding could turn
    into a gap."""
    candidate = find_candidate(PRESET, 4, 14, 76.91, 2)
    config = PRESET
    for _ in range(4):
        # The lowest elevation of the highest satellite is itself the limit at which nothing is left. Each
        # round knows it to about 1e-8 degrees.
        verdict = check_exactly(design_of(config, 1000e3, candidate), zone_of(config), tolerance_deg=1e-9)
        config = replace(config, min_elevation_deg=verdict.best_elevation_deg - 4e-8)
    inclination_deg = float(candidate["inclination_deg"])
    return replace(
        config,
        num_planes_range=(4, 4),
        sats_per_plane_range=(13, 15),
        inclination_deg=EvenlySpaced(first=inclination_deg, last=inclination_deg, count=1),
        orbit_heights_km=(1000.0,),
    )


def test_an_undecided_design_does_not_count_as_covering_and_is_reported(
    without_margin: SynthesisConfig, tmp_path: Path, capsys, caplog
) -> None:
    candidate = find_candidate(without_margin, 4, 14, without_margin.inclination_deg.first, 2)
    with caplog.at_level(logging.WARNING, logger="walkersim"):
        result = gridsearch(without_margin, 1000e3, num_threads=1)
    assert "Undecided, margin between -" in caplog.text
    assert result.undecided_indices == (candidate["index"],)
    assert candidate["index"] not in result.passing["index"]
    size = next(size for size in result.sizes if size.num_sats == 56)
    assert (size.num_passed, size.num_undecided, sum(size.num_rejected)) == (0, 1, 3)
    assert "4 candidates, no gap found in 0, 1 undecided" in describe_size(size, PRESET.latitude_range_deg)
    text, gap = explain_design(without_margin, 1000e3, candidate)
    assert "Undecided: " in text and gap is None

    save_config(without_margin, tmp_path / "search.toml")
    folder = tmp_path / "out"
    assert (
        walkersim_main(["synthesize", "numerical", str(tmp_path / "search.toml"), "--output", str(folder)])
        == 0
    )
    assert "Undecided: 1 candidate, with neither a proof nor a gap" in capsys.readouterr().out
    performance = json.loads((folder / "summary.json").read_text(encoding="utf-8"))["filter_performance"]
    assert performance["num_undecided"] == 1
    assert read_sweep(folder).altitudes[0].undecided_indices == (candidate["index"],)


def test_an_undecided_design_is_tried_again_at_the_next_orbit_height() -> None:
    grid = candidate_grid(PRESET)
    assert candidates_left(PRESET, grid, [], undecided_above=[7])["index"].tolist() == [7]
    row = grid[1000]
    passing = [PassingDesign(**{name: row[name].item() for name in row.dtype.names})]
    left = candidates_left(PRESET, grid, passing, undecided_above=[7])["index"].tolist()
    assert left[:2] == [7, 1000]


STATION = GroundStationConfig(name="Svalbard", latitude_deg=78.2, longitude_deg=15.4)


@pytest.mark.parametrize(
    ("setting", "way_out"),
    [
        ({"propagator": "sgp4"}, 'propagator = "kepler" would do'),
        ({"earth_frame": "iau_2006"}, 'earth_frame = "equator_of_date" would do'),
        ({"longitude_range_deg": (-73.0, 33.0)}, r"longitude_range_deg = \[-180, 180\] would do"),
        ({"backhaul": BackhaulConfig(ground_stations=(STATION,))}, r"without \[backhaul\]"),
        ({"fast": StageConfig(num_ues=800, duration_s=180_000, min_coverage_pct=99.9)}, "allows gaps"),
    ],
)
def test_asking_for_a_proof_where_there_is_none_is_refused_with_the_way_out(setting, way_out: str) -> None:
    with pytest.raises(ValueError, match=way_out) as error:
        replace(PRESET, **setting)
    assert 'verification = "sampled", which gives evidence instead of a proof' in str(error.value)
    assert replace(PRESET, verification="sampled", **setting).verification == "sampled"


def test_sampled_stages_cannot_be_given_to_an_exact_search() -> None:
    with pytest.raises(ValueError, match='verification = "sampled"'):
        gridsearch(SMALL_SEARCH, ORBIT_HEIGHT_m, stages=stages_of(SMALL_SEARCH))


@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    config = replace(SMALL_SEARCH, target_num_candidates=1, orbit_heights_km=(1200.0, 1190.0))
    path = tmp_path_factory.mktemp("exact")
    sweep(config, path)
    return path


def test_the_design_shown_has_the_largest_margin_and_the_files_say_that_it_is_proven(folder: Path) -> None:
    altitude = json.loads((folder / "altitudes/1200km.json").read_text(encoding="utf-8"))
    margins_deg = [design["margin_deg"] for design in altitude["passing"]]
    assert len(margins_deg) > 1 and min(margins_deg) >= 0
    head, *rows = (folder / "optimal_constellations.csv").read_text(encoding="utf-8").splitlines()
    assert head.split(",")[:8] == (
        "orbit_height_km constellation_type num_planes sats_per_plane num_sats inclination_deg phasing "
        "margin_deg".split()
    )
    shown_margin = next(row for row in rows if row.startswith("1200,walker_delta")).split(",")[7]
    assert 0 <= max(margins_deg) - float(shown_margin) < 1e-4  # rounded down
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    assert summary["verification"] == "exact" and "evidence" not in summary


def test_explain_gives_the_margin_or_the_worst_place(folder: Path, capsys) -> None:
    design = "--planes 7 --sats-per-plane 6 --phasing 2".split()
    command = ["synthesize", "explain", str(folder), "--orbit-height-km", "1200", *design]
    assert walkersim_main([*command, "--inclination-deg", "72.5"]) == 0
    text = capsys.readouterr().out
    assert "Covers the region: proven" in text and "The margin is 0.2" in text

    assert walkersim_main([*command, "--inclination-deg", "71"]) == 0
    text = capsys.readouterr().out
    assert "Fails. The worst gap is at latitude" in text and "The margin is -" in text

    assert walkersim_main([*command, "--inclination-deg", "71", "--start-times", "5"]) == 1
    assert "holds for every start" in capsys.readouterr().err


def test_explain_draws_an_exact_gap(folder: Path) -> None:
    design = "--planes 7 --sats-per-plane 6 --phasing 2 --inclination-deg 71".split()
    picture = folder / "gap.png"
    command = ["synthesize", "explain", str(folder), "--orbit-height-km", "1200", *design]
    assert walkersim_main([*command, "--draw", str(picture)]) == 0
    assert "worst gap" in json.loads(picture.with_suffix(".json").read_text(encoding="utf-8"))["notes"]


def test_the_command_says_what_is_proven(tmp_path: Path, capsys) -> None:
    config: SynthesisConfig = replace(
        SMALL_SEARCH, target_num_candidates=1, orbit_heights_km=(1200.0,), min_num_sats=40
    )
    save_config(config, tmp_path / "small.toml")
    arguments = [str(tmp_path / "small.toml"), "--output", str(tmp_path / "out")]
    assert walkersim_main(["synthesize", "numerical", *arguments]) == 0
    printed = capsys.readouterr().out
    assert "Proven for " in printed and "evidence" not in printed
    assert "Every smaller design in the configured ranges has a gap (fewer than 40 satellites" in printed


def test_a_gap_can_be_simulated_again_from_the_files(folder: Path) -> None:
    config = read_sweep(folder).config
    for altitude in read_sweep(folder).altitudes:
        for size in altitude.sizes:
            if size.closest is None:
                continue
            closest = size.closest
            design = find_candidate(
                config, closest.num_planes, closest.sats_per_plane, closest.inclination_deg, closest.phasing
            )
            orbits = design_of(config, altitude.orbit_height_km * 1e3, design).orbits(zone_of(config))
            propagator = create_propagator("kepler", orbits, config.start_time_utc)
            place = ([closest.latitude_deg], [closest.longitude_deg], [closest.seconds_since_start])
            for limit_deg, coverage_pct in (
                (config.min_elevation_deg, 0),
                (closest.best_elevation_deg + 1e-9, 0),
                (closest.best_elevation_deg - 1e-9, 100),
            ):
                assert simulate_coverage(propagator, *place, limit_deg).worst_coverage_pct == coverage_pct


def test_a_folder_from_before_the_time_was_stored_in_full_still_loads_and_explains(
    folder: Path, tmp_path: Path, capsys
) -> None:
    old = tmp_path / "old"
    shutil.copytree(folder, old)
    for path in (old / "altitudes").glob("*.json"):
        altitude = json.loads(path.read_text(encoding="utf-8"))
        for size in altitude["sizes"]:
            if size["closest"]:
                del size["closest"]["seconds_since_start"]
        path.write_text(json.dumps(altitude), encoding="utf-8")
    sizes = [size for altitude in read_sweep(old).altitudes for size in altitude.sizes]
    closest = next(size.closest for size in sizes if size.closest)
    assert closest.seconds_since_start is None and closest.time_utc.endswith("Z")
    assert walkersim_main(["synthesize", "table", str(old)]) == 0
    design = "--planes 7 --sats-per-plane 6 --phasing 2 --inclination-deg 71".split()
    assert walkersim_main(["synthesize", "explain", str(old), "--orbit-height-km", "1200", *design]) == 0
    assert "Fails. The worst gap is at latitude" in capsys.readouterr().out

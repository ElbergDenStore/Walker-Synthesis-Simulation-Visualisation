"""The altitude sweep: stopping and resuming, the hint from the orbit height above, and the files."""

import csv
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.plotting.figures.designs import read_designs
from walkersim.synthesis import sweep as sweep_module
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.sweep import main, parse_heights, representative_design, search_with_hint, sweep
from walkersim.synthesis.sweep_files import PassingDesign, filter_performance, read_sweep, write_overview

# 54 candidates of 48 to 70 satellites per orbit height, with the real limits but fewer users and time steps.
SMALL_SWEEP = replace(
    load_preset("regional_delta"),
    run_name="small",
    orbit_heights_km=EvenlySpaced(first=1100, last=1200, count=5),
    num_planes_range=(4, 5),
    sats_per_plane_range=(12, 14),
    inclination_deg=EvenlySpaced(first=76, last=77, count=2),
    ultrafast=StageConfig(num_ues=50, duration_s=3 * 3600, min_coverage_pct=99),
    fast=StageConfig(num_ues=100, duration_s=20 * 3600, min_coverage_pct=99.9),
    detailed=DetailedStageConfig(certainty=0.9, uncovered_area_fraction=0.01, uncovered_time_fraction=0.01),
    seed=1,
)


def without_times(value):
    """Return JSON values without the measured times, which differ from run to run."""
    if isinstance(value, dict):
        return {key: without_times(item) for key, item in value.items() if not key.endswith("_time_s")}
    if isinstance(value, list):
        return [without_times(item) for item in value]
    return value


def contents_of(folder: Path) -> dict[str, object]:
    """Return every file of a sweep by its relative path, without the measured times."""
    contents = {}
    for path in sorted(folder.rglob("*")):
        if path.is_dir():
            continue
        content: object = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            content = without_times(json.loads(path.read_text(encoding="utf-8")))
        elif path.parent.name == "altitudes":
            with path.open(newline="", encoding="utf-8") as file:
                content = [
                    {key: value for key, value in row.items() if not key.startswith("evaluation_time_")}
                    for row in csv.DictReader(file)
                ]
        contents[str(path.relative_to(folder))] = content
    return contents


def test_a_killed_and_resumed_sweep_equals_an_uninterrupted_one(tmp_path: Path) -> None:
    # More users in the last stage than in the other tests, so that there is time to kill it.
    detailed = DetailedStageConfig(
        certainty=0.99, uncovered_area_fraction=0.002, uncovered_time_fraction=0.002
    )
    save_config(replace(SMALL_SWEEP, detailed=detailed), tmp_path / "sweep.toml")
    config = load_config(tmp_path / "sweep.toml")
    killed = tmp_path / "killed"
    command = (
        "import sys; from walkersim.synthesis.sweep import main; "
        "sys.exit(main([sys.argv[1], '--output', sys.argv[2], '--threads', '2']))"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", command, tmp_path / "sweep.toml", killed], stderr=subprocess.DEVNULL
    )
    first_altitude = killed / "altitudes" / "1200km.json"
    deadline_s = time.monotonic() + 60
    while not first_altitude.exists() and process.poll() is None and time.monotonic() < deadline_s:
        time.sleep(0.001)
    process.kill()
    assert process.wait() == -signal.SIGKILL

    finished_before = {path.name: path.stat().st_mtime_ns for path in first_altitude.parent.glob("*.json")}
    assert 1 <= len(finished_before) < config.orbit_heights_km.count
    sweep(config, killed, num_threads=2)
    uninterrupted = tmp_path / "uninterrupted"
    sweep(config, uninterrupted, num_threads=2)

    for name, modified_ns in finished_before.items():
        assert (first_altitude.parent / name).stat().st_mtime_ns == modified_ns, f"{name} was searched again"
    assert contents_of(killed) == contents_of(uninterrupted)
    assert len(contents_of(killed)) == 2 * config.orbit_heights_km.count + 3


@pytest.mark.parametrize("interrupted_rename", range(1, 9))
def test_a_sweep_that_stops_at_any_file_resumes(tmp_path: Path, monkeypatch, interrupted_rename: int) -> None:
    """Two orbit heights rename nine files. Stop just before each but the first, the configuration."""
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1150, last=1200, count=2))
    sweep(config, tmp_path / "uninterrupted")

    rename = os.replace
    num_renamed = 0

    def rename_or_stop(source: Path, target: Path) -> None:
        nonlocal num_renamed
        if num_renamed == interrupted_rename:
            raise KeyboardInterrupt
        num_renamed += 1
        rename(source, target)

    monkeypatch.setattr(os, "replace", rename_or_stop)
    with pytest.raises(KeyboardInterrupt):
        sweep(config, tmp_path / "stopped")
    monkeypatch.undo()

    sweep(config, tmp_path / "stopped")
    assert contents_of(tmp_path / "stopped") == contents_of(tmp_path / "uninterrupted")


def test_each_orbit_height_gets_the_size_found_above_it(tmp_path: Path) -> None:
    result = sweep(SMALL_SWEEP, tmp_path)
    assert [altitude.orbit_height_km for altitude in result.altitudes] == [1200, 1175, 1150, 1125, 1100]
    assert result.altitudes[0].hint_total_sats == 0
    for above, altitude in zip(result.altitudes, result.altitudes[1:], strict=False):
        assert altitude.hint_total_sats == above.selected.total_sats
        assert altitude.num_rechecked == len(above.near_misses)

    for altitude in result.altitudes:
        without_hint = gridsearch(SMALL_SWEEP, altitude.orbit_height_km * 1e3)
        assert altitude.selected.total_sats == without_hint.passing["total_sats"][0]


def test_a_near_miss_that_passes_corrects_a_hint_that_is_too_high() -> None:
    """At 1200 km designs of 48, 52, 56 and 60 satellites pass, so a hint of 60 is wrong."""
    trusted, no_near_misses = search_with_hint(SMALL_SWEEP, 1200e3, 60, near_misses=())
    assert trusted.passing["total_sats"][0] == 60
    assert no_near_misses == ()

    smallest = gridsearch(SMALL_SWEEP, 1200e3).passing[0]
    assert smallest["total_sats"] == 48
    corrected, _ = search_with_hint(SMALL_SWEEP, 1200e3, 60, near_misses=[int(smallest["index"])])
    np.testing.assert_array_equal(corrected.passing, gridsearch(SMALL_SWEEP, 1200e3).passing)


def test_near_misses_are_smaller_designs_that_passed_the_first_stage_only() -> None:
    # At 1050 km the smallest design has more than 52 satellites, and smaller ones pass the first stage.
    search, near_misses = search_with_hint(SMALL_SWEEP, 1050e3, 0, near_misses=())
    everything = gridsearch(replace(SMALL_SWEEP, target_num_candidates=1000), 1050e3)
    smallest_size = everything.passing["total_sats"][0]
    is_smaller = everything.candidates["total_sats"] < smallest_size
    expected = everything.candidates["index"][is_smaller & everything.passed[:, 0]].tolist()
    assert list(near_misses) == expected != []

    # They stay near misses below the hint until they fail the first stage.
    _, kept = search_with_hint(SMALL_SWEEP, 1050e3, int(smallest_size), near_misses)
    assert kept == near_misses
    _, kept = search_with_hint(SMALL_SWEEP, 600e3, int(smallest_size), near_misses)
    assert not set(kept) & set(near_misses)
    assert search.passing["total_sats"][0] == smallest_size


def test_nothing_passes(tmp_path: Path) -> None:
    heights = EvenlySpaced(first=300, last=310, count=2)
    result = sweep(replace(SMALL_SWEEP, orbit_heights_km=heights), tmp_path)
    assert [altitude.selected for altitude in result.altitudes] == [None, None]
    with (tmp_path / "optimal_constellations.csv").open(newline="") as file:
        assert {row["constellation_type"] for row in csv.DictReader(file)} == {"walker_star"}


def design(inclination_deg: float, phasing: float = 2) -> PassingDesign:
    return PassingDesign(4, 14, 56, inclination_deg, phasing)


def test_the_representative_is_nearest_the_middle_of_the_band() -> None:
    assert representative_design([design(70), design(76), design(76.5), design(80)]) == design(76)
    assert representative_design([design(76)]) == design(76)
    # 75.1 and 75.2 are equally near the middle, and so are the two phasings.
    in_grid_order = [design(75, 1), design(75.1, 1), design(75.2, 1), design(75.3, 1), design(75.1, 2)]
    assert representative_design(in_grid_order) == design(75.1, 1)


def test_the_table_of_constellations(tmp_path: Path) -> None:
    result = sweep(SMALL_SWEEP, tmp_path)
    deltas = read_designs(tmp_path / "optimal_constellations.csv", "walker_delta")
    assert [delta.orbit_height_km for delta in deltas] == [1100, 1125, 1150, 1175, 1200]
    assert [delta.total_sats for delta in deltas] == [
        altitude.selected.total_sats for altitude in reversed(result.altitudes)
    ]
    stars = read_designs(tmp_path / "optimal_constellations.csv", "walker_star")
    assert (stars[-1].num_planes, stars[-1].sats_per_plane) == (4, 13)  # Table 4 of the paper, 1200 km


@pytest.mark.parametrize("name", ["star", "regional_delta"])
def test_the_stored_sweeps_are_complete_and_their_tables_fit_their_orbit_heights(
    tmp_path: Path, name
) -> None:
    stored = Path(__file__).parents[2] / "data" / "sweeps" / name
    shutil.copytree(stored, tmp_path / name)
    write_overview(tmp_path / name)
    assert contents_of(tmp_path / name) == contents_of(stored)
    result = read_sweep(stored)
    assert result.config == load_preset(name)
    assert len(result.altitudes) == 71


def test_the_filter_table_adds_up_the_candidate_tables(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, target_num_candidates=5)
    result = sweep(config, tmp_path)
    performance = filter_performance(tmp_path)

    rows = []
    for path in (tmp_path / "altitudes").glob("*.csv"):
        with path.open(newline="") as file:
            rows += csv.DictReader(file)
    for stage in performance.stages:
        times_s = [float(row[f"evaluation_time_{stage.name}_s"]) for row in rows]
        assert stage.num_entered == np.count_nonzero(~np.isnan(times_s))
        assert stage.mean_evaluation_time_s == pytest.approx(np.nanmean(times_s))
    assert performance.num_valid_designs == sum(row["is_passing"] == "True" for row in rows)
    assert performance.num_valid_designs >= 5 * len(result.altitudes)
    assert performance.full_grid_size == 54 * 5
    assert performance.stages[0].num_entered <= performance.reduced_grid_size <= performance.full_grid_size


def test_another_configuration_does_not_continue_a_sweep(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1200, last=1200, count=1))
    sweep(config, tmp_path)
    other = replace(config, seed=2)
    with pytest.raises(ValueError, match="another configuration"):
        sweep(other, tmp_path)
    assert sweep(other, tmp_path, resume=False).config == other


def test_command_line(tmp_path: Path, monkeypatch, capsys) -> None:
    calls = []

    def record(config, folder, **options):
        calls.append((config, options))
        return sweep(replace(SMALL_SWEEP, orbit_heights_km=config.orbit_heights_km), folder)

    monkeypatch.setattr(sweep_module, "sweep", record)
    arguments = ["star", "--output", str(tmp_path), "--threads", "2", "--heights-km", "1100:50:1200"]
    assert main(arguments) == 0
    config, options = calls[0]
    assert config.kind == "star"
    assert options == {"num_threads": 2, "resume": True}
    assert len(read_sweep(tmp_path).altitudes) == 3
    assert "3 orbit heights" in capsys.readouterr().out


def test_command_line_reports_a_wrong_configuration(capsys) -> None:
    assert main(["default_walker_star"]) == 1
    assert "describes a simulation" in capsys.readouterr().err


def test_heights_as_text() -> None:
    np.testing.assert_array_equal(parse_heights("500:10:1200").values(), np.arange(500, 1201, 10))
    np.testing.assert_array_equal(parse_heights("1000").values(), [1000])
    with pytest.raises(SystemExit):
        main(["star", "--heights-km", "500:30:1000"])

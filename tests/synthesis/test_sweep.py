"""The altitude sweep: stopping and resuming, what a greater orbit height rules out, and the files."""

import csv
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import h5py
import numpy as np
import pytest

from walkersim.cli import main as walkersim_main
from walkersim.config.presets import load_preset
from walkersim.config.synthesis import DetailedStageConfig, EvenlySpaced, StageConfig
from walkersim.config.toml_files import load_config, save_config
from walkersim.plotting.figures.designs import read_designs
from walkersim.propagation import create_propagator
from walkersim.reference.visibility import look_angles
from walkersim.synthesis import sweep as sweep_module
from walkersim.synthesis.candidates import candidate_grid, design_of, zone_of
from walkersim.synthesis.gridsearch import gridsearch
from walkersim.synthesis.passing_designs import PassingDesign
from walkersim.synthesis.rejections import NOT_REJECTED
from walkersim.synthesis.stages import stage_samples, stages_of
from walkersim.synthesis.sweep import OtherSearchError, candidates_left, main, sweep
from walkersim.synthesis.sweep_files import filter_performance, read_sweep

# 54 candidates of 48 to 70 satellites per orbit height, with fewer users and time steps than the real
# stages.
SMALL_SWEEP = replace(
    load_preset("regional_delta"),
    verification="sampled",
    orbit_heights_km=EvenlySpaced(first=1100, last=1200, count=5),
    num_planes_range=(4, 5),
    sats_per_plane_range=(12, 14),
    inclination_deg=EvenlySpaced(first=76, last=77, count=2),
    ultrafast=StageConfig(num_ues=50, duration_s=3 * 3600),
    fast=StageConfig(num_ues=100, duration_s=20 * 3600),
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
        content: object
        if path.suffix == ".h5":
            with h5py.File(path) as file:
                content = {name: values[()].tobytes() for name, values in file.items()}
        elif path.suffix == ".json":
            content = without_times(json.loads(path.read_text(encoding="utf-8")))
        else:
            content = path.read_text(encoding="utf-8")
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


def test_a_sweep_finds_what_a_search_of_the_whole_grid_finds_without_what_failed_above(
    tmp_path: Path,
) -> None:
    # Users in rows and even time steps, because they miss a gap here.
    config = replace(SMALL_SWEEP, user_layout="equal_area", moment_layout="even", closer_look=False)
    result = sweep(config, tmp_path)
    assert [altitude.orbit_height_km for altitude in result.altitudes] == [1200, 1175, 1150, 1125, 1100]
    grid = candidate_grid(config)
    left = grid
    num_lucky = 0
    for altitude in result.altitudes:
        assert altitude.reduced_grid_size == len(left)
        whole_grid = gridsearch(config, altitude.orbit_height_km * 1e3).passing
        smallest = whole_grid["index"][whole_grid["num_sats"] == whole_grid["num_sats"][0]]
        found = [design.index for design in altitude.passing]
        # With so few samples, a design whose gap was seen at a greater height can pass by luck.
        assert found == [index for index in smallest.tolist() if index in left["index"]]
        num_lucky += len(smallest) - len(found)

        num_larger = np.count_nonzero(grid["num_sats"] > altitude.selected.num_sats)
        left = candidates_left(config, grid, altitude.passing)
        assert len(left) == len(found) + num_larger < len(grid)
    assert num_lucky == 1


def test_a_gap_at_one_height_is_a_gap_at_every_lower_one() -> None:
    """The argument in `candidates_left`, with the satellites and users frozen at the moment of the gap."""
    result = gridsearch(replace(SMALL_SWEEP, target_num_candidates=1000), 1100e3)
    stage = stages_of(SMALL_SWEEP)[1]  # it has more users than the first
    users, times_s = stage_samples(SMALL_SWEEP, stage, 0, SMALL_SWEEP.start_time_utc)
    num_compared = 0
    for candidate in result.candidates[result.rejections["stage"] == 0]:
        start = SMALL_SWEEP.start_time_utc
        best_elevation_deg = []
        for orbit_height_m in (1100e3, 1090e3, 900e3, 500e3):
            orbits = design_of(SMALL_SWEEP, orbit_height_m, candidate).orbits(zone_of(SMALL_SWEEP))
            positions_m = create_propagator("kepler", orbits, start).positions_ecef(times_s[:1])
            elevation_deg, _, _ = look_angles(positions_m, users.latitude_deg, users.longitude_deg)
            best_elevation_deg.append(elevation_deg.max(axis=-1)[:, 0])
        for higher, lower in pairwise(best_elevation_deg):
            has_gap = higher < SMALL_SWEEP.min_elevation_deg
            assert (lower[has_gap] < higher[has_gap]).all()
            num_compared += np.count_nonzero(has_gap)
    assert num_compared > 100


def test_what_is_left_depends_on_whether_a_failure_is_a_proof() -> None:
    grid = candidate_grid(SMALL_SWEEP)
    row = grid[grid["num_sats"] == 52][1]
    passing = [PassingDesign(**{name: row[name].item() for name in row.dtype.names})]
    left = candidates_left(SMALL_SWEEP, grid, passing)
    assert left["index"].tolist() == [row["index"], *grid["index"][grid["num_sats"] > 52]]
    assert len(candidates_left(SMALL_SWEEP, grid, [])) == 0

    with_threshold = replace(SMALL_SWEEP, fast=replace(SMALL_SWEEP.fast, min_coverage_pct=99.9))
    assert len(candidates_left(with_threshold, grid, passing)) == np.count_nonzero(grid["num_sats"] >= 52)
    assert len(candidates_left(with_threshold, grid, [])) == len(grid)
    for other in (replace(SMALL_SWEEP, propagator="sgp4"), load_preset("star")):
        assert (
            len(candidates_left(other, grid, passing)) == len(candidates_left(other, grid, [])) == len(grid)
        )


def test_nothing_passes(tmp_path: Path) -> None:
    heights = EvenlySpaced(first=300, last=310, count=2)
    result = sweep(replace(SMALL_SWEEP, orbit_heights_km=heights), tmp_path)
    assert [altitude.selected for altitude in result.altitudes] == [None, None]
    with (tmp_path / "optimal_constellations.csv").open(newline="") as file:
        assert {row["constellation_type"] for row in csv.DictReader(file)} == {"walker_star_analytical"}


def test_the_table_of_constellations(tmp_path: Path) -> None:
    result = sweep(SMALL_SWEEP, tmp_path)
    deltas = read_designs(tmp_path / "optimal_constellations.csv", "walker_delta")
    assert [delta.orbit_height_km for delta in deltas] == [1100, 1125, 1150, 1175, 1200]
    assert [delta.num_sats for delta in deltas] == [
        altitude.selected.num_sats for altitude in reversed(result.altitudes)
    ]
    stars = read_designs(tmp_path / "optimal_constellations.csv", "walker_star_analytical")
    assert (stars[-1].num_planes, stars[-1].sats_per_plane) == (4, 12)


@pytest.mark.parametrize("name", ["star", "regional_delta"])
def test_the_stored_sweeps_are_complete_and_their_tables_fit_their_orbit_heights(
    tmp_path: Path, name
) -> None:
    stored = Path(__file__).parents[2] / "data" / "sweeps" / name
    shutil.copytree(stored, tmp_path / name)
    (tmp_path / name / "optimal_constellations.csv").unlink()
    assert walkersim_main(["synthesize", "table", str(tmp_path / name)]) == 0
    assert contents_of(tmp_path / name) == contents_of(stored)
    result = read_sweep(stored)
    assert result.config == load_preset(name)
    assert len(result.altitudes) == 71


def test_the_table_command_needs_a_sweep(tmp_path: Path, capsys) -> None:
    assert walkersim_main(["synthesize", "table", str(tmp_path)]) == 1
    assert "holds no finished orbit height" in capsys.readouterr().err


def test_the_filter_table_adds_up_the_candidate_tables(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, target_num_candidates=5)
    result = sweep(config, tmp_path)
    performance = filter_performance(tmp_path)

    stage_numbers = []
    for path in (tmp_path / "altitudes").glob("*.h5"):
        with h5py.File(path) as file:
            stage_numbers += file["stage"][()].tolist()
    stage_numbers = np.array(stage_numbers)
    has_passed = stage_numbers == NOT_REJECTED
    for number, stage in enumerate(performance.stages):
        assert stage.num_entered == np.count_nonzero(has_passed | (stage_numbers >= number))
        assert stage.num_passed == np.count_nonzero(has_passed | (stage_numbers > number))
        assert stage.mean_num_samples == stage.num_samples / stage.num_entered
    assert performance.num_valid_designs == np.count_nonzero(has_passed)
    assert performance.num_valid_designs >= 5 * len(result.altitudes)
    assert performance.full_grid_size == 54 * 5
    assert performance.stages[0].num_entered <= performance.reduced_grid_size <= performance.full_grid_size


def test_another_configuration_does_not_continue_a_sweep(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1200, last=1200, count=1))
    sweep(config, tmp_path)
    other = replace(config, seed=2)
    with pytest.raises(OtherSearchError, match="holds a search with another seed$"):
        sweep(other, tmp_path)
    assert sweep(other, tmp_path, resume=False).config == other


def without_newer_settings(config_path: Path) -> None:
    """Make a stored configuration one from before the settings of decision D66."""
    lines = config_path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if not line.startswith(("moment_layout", "closer_look"))]
    assert len(kept) == len(lines) - 2
    config_path.write_text("".join(kept), encoding="utf-8")


def test_a_sampled_search_from_before_is_read_as_what_it_did_and_not_continued_in_another_way(
    tmp_path: Path, capsys
) -> None:
    height = EvenlySpaced(first=1200, last=1200, count=1)
    as_before = replace(SMALL_SWEEP, orbit_heights_km=height, moment_layout="even", closer_look=False)
    sweep(as_before, tmp_path / "old")
    without_newer_settings(tmp_path / "old/config.toml")
    stored = read_sweep(tmp_path / "old")
    assert stored.config == as_before

    # What `explain` says of the designs is what the search stored.
    passed = stored.altitudes[0].selected
    design = ["--planes", passed.num_planes, "--sats-per-plane", passed.sats_per_plane]
    design += ["--inclination-deg", passed.inclination_deg, "--phasing", passed.phasing]
    assert walkersim_main(["synthesize", "explain", str(tmp_path / "old"), *map(str, design)]) == 0
    said = capsys.readouterr().out
    assert "No gap found among the sampled users" in said and "closer look" not in said

    # The file of a person that names neither setting asks for the search as it is now.
    save_config(replace(as_before, moment_layout="random", closer_look=True), tmp_path / "new.toml")
    without_newer_settings(tmp_path / "new.toml")
    command = [str(tmp_path / "new.toml"), "--output", str(tmp_path / "old")]
    before = contents_of(tmp_path / "old")
    assert main(command) == 1
    message = capsys.readouterr().err
    assert "another moment_layout, closer_look (there: moment_layout = even, closer_look = False)" in message
    assert "--no-resume to delete that search and start again" in message
    assert contents_of(tmp_path / "old") == before
    # It goes on if it is asked for what it did, and begins again if that is asked for.
    assert sweep(as_before, tmp_path / "old").altitudes == stored.altitudes
    assert main([*command, "--no-resume"]) == 0
    assert read_sweep(tmp_path / "old").config.moment_layout == "random"


def test_an_exact_search_from_before_goes_on(tmp_path: Path) -> None:
    height = EvenlySpaced(first=1200, last=1200, count=1)
    config = replace(SMALL_SWEEP, orbit_heights_km=height, verification="exact")
    sweep(config, tmp_path)
    without_newer_settings(tmp_path / "config.toml")
    assert sweep(config, tmp_path).config == config


def test_command_line(tmp_path: Path, monkeypatch, capsys) -> None:
    calls = []

    def record(config, folder, **options):
        calls.append((config, options))
        return sweep(replace(SMALL_SWEEP, orbit_heights_km=config.orbit_heights_km), folder)

    monkeypatch.setattr(sweep_module, "sweep", record)
    arguments = ["star", "--output", str(tmp_path), "--threads", "2", "--orbit-height-km", "1100:50:1200"]
    assert main(arguments) == 0
    config, options = calls[0]
    assert config.kind == "star"
    assert options == {"num_threads": 2, "resume": True, "store_candidates": True}
    assert len(read_sweep(tmp_path).altitudes) == 3
    printed = capsys.readouterr().out
    assert "3 orbit heights in " in printed
    assert "Proven for " in printed


def test_the_table_of_candidates_can_be_left_out(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1200, last=1200, count=1))
    sweep(config, tmp_path, store_candidates=False)
    assert [path.name for path in (tmp_path / "altitudes").iterdir()] == ["1200km.json"]


def test_command_line_reports_a_wrong_configuration(capsys) -> None:
    assert main(["default_walker_star"]) == 1
    assert "describes a simulation" in capsys.readouterr().err


def test_a_used_folder_gives_the_way_out(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    heights = EvenlySpaced(first=1150, last=1200, count=2)
    save_config(replace(SMALL_SWEEP, orbit_heights_km=heights), Path("small.toml"))
    assert main(["small.toml"]) == 0
    assert len(read_sweep("runs/small").altitudes) == 2
    printed = capsys.readouterr().out
    assert "No gap was found among the sampled users in " in printed
    assert "This is evidence, not proof" in printed
    assert main(["small.toml", "--orbit-height-km", "1200"]) == 1
    message = capsys.readouterr().err
    assert "runs/small holds a search with another orbit_heights_km" in message
    assert "--output DIR" in message and "--no-resume" in message


def test_the_table_of_a_simulation_is_not_written(tmp_path: Path, capsys) -> None:
    save_config(load_preset("default_walker_delta"), tmp_path / "config.toml")
    assert walkersim_main(["synthesize", "table", str(tmp_path)]) == 1
    message = capsys.readouterr().err
    assert f"{tmp_path} holds a simulation. Give the folder of a search" in message
    assert "--output" not in message


@pytest.mark.parametrize("options", [[], ["--no-resume"]])
def test_a_folder_with_a_simulation_is_left_alone(tmp_path: Path, capsys, options: list[str]) -> None:
    save_config(load_preset("default_walker_delta"), tmp_path / "config.toml")
    before = (tmp_path / "config.toml").read_bytes()
    assert main(["star", "--output", str(tmp_path), *options]) == 1
    message = capsys.readouterr().err
    assert f"{tmp_path} holds a simulation. Add --output DIR" in message
    assert "--no-resume" not in message
    assert [path.name for path in tmp_path.iterdir()] == ["config.toml"]
    assert (tmp_path / "config.toml").read_bytes() == before


def test_the_table_is_not_written_into_the_folder_of_a_simulation(tmp_path: Path, capsys) -> None:
    sweep(replace(SMALL_SWEEP, orbit_heights_km=(1200.0,)), tmp_path)
    save_config(load_preset("default_walker_delta"), tmp_path / "config.toml")
    before = contents_of(tmp_path)
    assert walkersim_main(["synthesize", "table", str(tmp_path)]) == 1
    assert f"{tmp_path} holds a simulation" in capsys.readouterr().err
    assert contents_of(tmp_path) == before


def test_a_search_of_an_older_program_can_be_replaced(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text('task = "synthesize"\nold_setting = 1\n', encoding="utf-8")
    config = replace(SMALL_SWEEP, orbit_heights_km=(1200.0,))
    with pytest.raises(ValueError, match="unknown key 'old_setting'"):
        sweep(config, tmp_path)
    assert sweep(config, tmp_path, resume=False).config == config


def test_an_impossible_number_of_threads_is_refused_before_anything_happens(tmp_path: Path, capsys) -> None:
    assert main(["star", "--output", str(tmp_path / "star"), "--threads", "0"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    expected = "walkersim synthesize grid: the number of threads is 0, expected at least 1"
    assert printed.err.splitlines() == [expected]
    assert not (tmp_path / "star").exists()


def test_any_list_of_heights_can_be_searched(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, orbit_heights_km=(1200.0, 1100.0, 1150.0, 1190.0))
    result = sweep(config, tmp_path)
    assert [altitude.orbit_height_km for altitude in result.altitudes] == [1200, 1190, 1150, 1100]
    assert read_sweep(tmp_path).config == config


def test_the_log_has_one_row_per_orbit_height(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO, logger="walkersim")
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1150, last=1200, count=2))
    result = sweep(config, tmp_path)
    head, *rows = [record.getMessage() for record in caplog.records]
    assert "smallest Walker Delta" in head and "at 2 orbit heights" in head
    assert [row.split()[:2] for row in rows] == [
        [f"{altitude.orbit_height_km:g}", str(altitude.selected.num_sats)] for altitude in result.altitudes
    ]
    caplog.clear()
    sweep(config, tmp_path)
    assert all(record.getMessage().endswith("stored") for record in caplog.records[1:])

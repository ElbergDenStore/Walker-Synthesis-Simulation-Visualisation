"""`walkersim synthesize best-elevation`: its files, what it prints, and what it refuses."""

import csv
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from walkersim.cli import main as walkersim_main
from walkersim.config import BestElevationConfig, SmallestSearchConfig, load_config, load_preset, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.simulate import simulate
from walkersim.synthesis.best_elevation import progress
from walkersim.synthesis.best_elevation.command import find_best_elevation
from walkersim.synthesis.best_elevation.report import BETWEEN_IS_OPEN, answer, meaning, question, tables
from walkersim.synthesis.best_elevation.result_files import read_search, write_height
from walkersim.synthesis.best_elevation.search import ElevationAnswer, HIGHEST_deg, PlaneLimit
from walkersim.synthesis.best_elevation.search_result import HeightResult, KindResult
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.sweep import OtherSearchError

NORWAY = BestElevationConfig(
    kind="both", orbit_heights_km=(1100.0, 1200.0), latitude_range_deg=(58.0, 71.2), num_sats=30
)


@pytest.fixture(scope="module")
def norway(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of a finished search at two orbit heights."""
    folder = tmp_path_factory.mktemp("searches") / "norway"
    find_best_elevation(NORWAY, folder, num_threads=1)
    return folder


def run(*arguments: str) -> int:
    return walkersim_main(["synthesize", "best-elevation", *arguments])


def test_every_design_in_the_table_keeps_its_elevation_as_it_is_written(norway: Path) -> None:
    with open(norway / "designs.csv", newline="") as file:
        rows = list(csv.DictReader(file))
    search = read_search(norway)
    assert len(rows) == sum(len(height.designs) for height in search.heights) > 4
    for row in rows:
        spacing = row["plane_spacing_deg"]
        design = FoundDesign(
            orbit_height_km=float(row["orbit_height_km"]),
            kind=row["kind"],
            num_sats=int(row["num_sats"]),
            num_planes=int(row["num_planes"]),
            sats_per_plane=int(row["sats_per_plane"]),
            phasing=float(row["phasing"]),
            inclination_deg=float(row["inclination_deg"]),
            plane_spacing_deg=float(spacing) if spacing else None,
            margin_deg=float(row["margin_deg"]),
        )
        elevation_deg = float(row["min_elevation_deg"])
        assert check_exactly(design.design(), ZoneRequirement((58.0, 71.2), elevation_deg)).is_covered
        above = ZoneRequirement((58.0, 71.2), elevation_deg + 0.01)
        assert check_exactly(design.design(), above).has_gap


def test_a_day_with_the_best_design_has_no_gap_at_its_elevation(norway: Path) -> None:
    config, best = load_config(norway / "best_design.toml"), read_search(norway).best
    assert config.min_elevation_deg == best.min_elevation_deg
    assert config.constellation == best.design.constellation()
    assert simulate(replace(config, duration_s=7200.0)).coverage.worst_coverage_pct == 100
    assert len(list((norway / "designs").glob("*.toml"))) == sum(
        len(height.designs) for height in read_search(norway).heights
    )


def test_both_sides_of_the_answer_are_printed(norway: Path) -> None:
    search = read_search(norway)
    height = search.heights[1]
    best_deg = height.best.min_elevation_deg
    asked = question(NORWAY)
    assert "How high above the horizon can 30 satellites always keep one of them" in asked
    assert "any number of planes" in asked and "every polar Walker Star" in asked
    said = answer(NORWAY, height)
    assert f"1200 km: {best_deg:.2f} degrees" in said and f"reaches {best_deg + 0.01:.2f} degrees." in said
    assert "What fewer planes cost at 1100 km" in tables(search)
    assert "none searched with as few planes keeps 0.01 degrees more" in meaning(search)


def test_exactly_so_many_are_told_where_fewer_do_better(norway: Path) -> None:
    height = next(h for h in read_search(norway).heights if h.best.design.num_sats < NORWAY.num_sats)
    assert height.uses_all.design.num_sats == 30
    assert height.uses_all.min_elevation_deg <= height.best.min_elevation_deg
    said = answer(NORWAY, height)
    assert (
        "With exactly 30 satellites, the best of those searched reaches" in said
        and height.uses_all.design.walker_notation in said
    )


def test_what_could_not_be_decided_is_told(norway: Path) -> None:
    search = read_search(norway)
    height = search.heights[0]
    best = height.best
    delta = height.kinds[0]
    limits = (*delta.answer.limits[:-1], PlaneLimit(best.design.num_planes, 55.0))
    doubtful = replace(height, kinds=(replace(delta, answer=replace(delta.answer, limits=limits)),))
    said = answer(NORWAY, doubtful)
    assert f"reaches 55.00 degrees. {BETWEEN_IS_OPEN}" in said
    planes = best.design.num_planes
    assert f"With up to {planes} planes, none of those searched reaches 55.00" in tables(
        replace(search, heights=(doubtful,))
    )
    nothing = KindResult(
        "delta", ElevationAnswer((), (PlaneLimit(0, 0.0), PlaneLimit(3, 0.04)), None), 5, 0.0
    )
    said = answer(NORWAY, replace(height, kinds=(nothing,)))
    assert "no design was found, and some could not be decided." in said
    assert "satellites, reaches 0.04 degrees." in said


def test_a_finished_orbit_height_is_not_searched_again(norway: Path) -> None:
    before = {path: path.stat().st_mtime_ns for path in (norway / "heights").iterdir()}
    find_best_elevation(NORWAY, norway, num_threads=1)
    assert {path: path.stat().st_mtime_ns for path in (norway / "heights").iterdir()} == before
    with pytest.raises(OtherSearchError, match="with another num_sats$"):
        find_best_elevation(replace(NORWAY, num_sats=31), norway)


def test_a_search_for_the_smallest_gives_the_region(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    greenland = load_preset("greenland")
    options = ["--num-sats", "20", "--kind", "star", "--max-planes", "2", "--orbit-height-km", "1200"]
    assert run("greenland", *options, "--output", str(tmp_path), "--threads", "1") == 0
    assert load_config(tmp_path / "config.toml") == BestElevationConfig(
        kind="star",
        orbit_heights_km=load_config(tmp_path / "config.toml").orbit_heights_km,
        latitude_range_deg=greenland.latitude_range_deg,
        num_sats=20,
        max_num_planes=2,
    )
    assert "With more than the 2 planes that you allowed" in capsys.readouterr().out
    assert run("greenland") == 1
    assert "add --num-sats N" in capsys.readouterr().err
    assert run("regional_delta", "--num-sats", "20") == 1
    assert "use walkersim synthesize grid" in capsys.readouterr().err


def test_too_few_satellites_are_told_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("greenland", "--num-sats", "5", "--output", str(tmp_path), "--threads", "1") == 0
    said = capsys.readouterr().out
    assert "with at most 5 satellites, keeps a satellite above the horizon" in said and "at least 9" in said
    assert not (tmp_path / "designs.csv").exists()


def test_orbits_that_come_near_no_latitude_of_the_region_are_told(tmp_path: Path) -> None:
    config = BestElevationConfig(
        kind="delta",
        orbit_heights_km=(500.0,),
        latitude_range_deg=(80.0, 90.0),
        num_sats=20,
        inclination_range_deg=(10.0, 20.0),
    )
    search = find_best_elevation(config, tmp_path, num_threads=1)
    assert "no number of satellites is enough" in answer(config, search.heights[0])


def test_the_folder_of_another_search_is_left_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    save_config(load_preset("greenland"), tmp_path / "config.toml")
    assert run("greenland", "--num-sats", "5", "--output", str(tmp_path)) == 1
    assert "holds a search for the smallest constellation" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ({"num_sats": 0}, "num_sats is 0, expected a whole number from 1 to 10000"),
        ({"max_num_planes": 0}, "max_num_planes"),
        ({"latitude_range_deg": (70.0, 60.0)}, "latitude_range_deg"),
        ({"inclination_range_deg": (0.5, 1.4), "kind": "delta"}, "radians"),
    ],
)
def test_impossible_configurations_are_refused(setting: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        replace(NORWAY, **setting)


def test_the_other_question_keeps_every_setting() -> None:
    config = replace(NORWAY, min_satellites_in_view=2, max_num_planes=7)
    assert config.at_elevation(12.5) == SmallestSearchConfig(
        kind="both",
        orbit_heights_km=(1100.0, 1200.0),
        latitude_range_deg=(58.0, 71.2),
        min_elevation_deg=12.5,
        min_satellites_in_view=2,
        max_num_planes=7,
    )


def without_times(folder: Path) -> list:
    """Return what a search has found, without how long that took."""
    return [
        replace(
            height,
            kinds=tuple(replace(kind, search_time_s=0.0) for kind in height.kinds),
            uses_all_time_s=0.0,
            made_with={},
        )
        for height in read_search(folder).heights
    ]


@pytest.mark.parametrize("layouts_until_the_end", [0, 40, 300])
def test_a_search_whose_time_is_over_says_what_is_proven_and_goes_on_from_there(
    norway: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, layouts_until_the_end: int
) -> None:
    looks = iter(range(10**9))
    clock = SimpleNamespace(
        monotonic=lambda: 1e9 if next(looks) > layouts_until_the_end else 0.0, perf_counter=time.perf_counter
    )
    with monkeypatch.context() as patched:
        patched.setattr(progress, "time", clock)
        stopped = find_best_elevation(NORWAY, tmp_path, num_threads=1, max_minutes=1)
    assert not stopped.is_finished and stopped.num_heights_finished == 0
    (height,) = stopped.heights  # the greatest, from which satellites stand highest
    assert height.orbit_height_km == 1200
    settled = height.planes_settled
    finished = read_search(norway).heights[1]
    assert height.none_reaches_deg() == HIGHEST_deg  # nothing is said of all numbers of planes
    if settled:
        assert height.none_reaches_deg(settled) == finished.none_reaches_deg(settled)
    said = answer(NORWAY, height)
    assert "stopped" in said and "No constellation of those searched" not in said
    if stopped.best is not None:
        assert (tmp_path / "best_design.toml").is_file()
        assert len(list((tmp_path / "designs").glob("*.toml"))) == len(height.designs)
        assert "90.00" not in said + tables(stopped)
        assert "goes on from here" in meaning(stopped)

    find_best_elevation(NORWAY, tmp_path, num_threads=1)
    assert without_times(tmp_path) == without_times(norway)
    assert len(list((tmp_path / "designs").glob("*.toml"))) == len(list((norway / "designs").glob("*.toml")))


def test_what_is_proven_is_on_disk_while_the_search_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    known = []

    def write(folder: Path, height: HeightResult) -> None:
        known.append(height)
        write_height(folder, height)

    monkeypatch.setattr(progress, "SECONDS_BETWEEN_WRITING", -1.0)  # after every number of planes
    monkeypatch.setattr(progress, "write_height", write)
    find_best_elevation(replace(NORWAY, orbit_heights_km=(1200.0,)), tmp_path, num_threads=1)
    best = [height.best.min_elevation_deg for height in known if height.best is not None]
    assert best == sorted(best) and len(set(best)) > 2
    assert [height.is_finished for height in known].count(True) == 1 and known[-1].is_finished
    # The kinds take turns: the Stars are searched while the Deltas wait after their first six planes.
    settled = [[kind.answer.planes_settled for kind in height.kinds] for height in known]
    assert [6, 3] in settled and [6, 6] in settled and [25, 6] in settled


def test_the_users_of_the_designs_can_stand_in_the_south(tmp_path: Path) -> None:
    options = ["--num-sats", "20", "--kind", "star", "--max-planes", "2", "--threads", "1"]
    options += ["--side", "south", "--max-minutes", "5", "--output", str(tmp_path)]
    assert run("greenland", *options) == 0
    assert load_config(tmp_path / "best_design.toml").latitude_range_deg == (-83.6, -59.8)
    assert load_config(tmp_path / "config.toml").latitude_range_deg == (59.8, 83.6)

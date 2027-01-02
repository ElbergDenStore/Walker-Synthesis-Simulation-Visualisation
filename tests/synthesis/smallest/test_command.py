"""`walkersim synthesize numerical`: its files, what it prints, and that a stopped search continues."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from walkersim.cli import main as walkersim_main
from walkersim.config import EvenlySpaced, SmallestSearchConfig, load_config, load_preset, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.simulate import orbits_from_config, simulate
from walkersim.synthesis.smallest import progress, search
from walkersim.synthesis.smallest.command import find_smallest
from walkersim.synthesis.smallest.layouts import DeltaLayout, Layout
from walkersim.synthesis.smallest.meaning import meaning
from walkersim.synthesis.smallest.report import first_answer, question, tables
from walkersim.synthesis.smallest.result_files import (
    height_path,
    read_search,
    simulation_of,
    zone_of,
)
from walkersim.synthesis.smallest.search_result import SMALLEST_SO_FAR, THE_SMALLEST
from walkersim.synthesis.sweep import OtherSearchError

NORWAY = SmallestSearchConfig(
    kind="both", orbit_heights_km=(1100.0, 1200.0), latitude_range_deg=(58.0, 71.2), min_elevation_deg=20.0
)


@pytest.fixture(scope="module")
def norway(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of a finished search at two orbit heights."""
    folder = tmp_path_factory.mktemp("searches") / "norway"
    find_smallest(NORWAY, folder, num_threads=1)
    return folder


def without_times(folder: Path) -> list[dict]:
    """Return the content of all files of orbit heights, without what may differ from run to run."""
    heights = []
    for path in sorted((folder / "heights").glob("*.json")):
        height = json.loads(path.read_text())
        del height["made_with"]
        for kind in height["kinds"]:
            for name in ("search_time_s", "num_layouts"):
                del kind[name]
        heights.append(height)
    return heights


def test_every_design_in_the_table_covers_as_it_is_written(norway: Path) -> None:
    whole_region = ZoneRequirement(NORWAY.latitude_range_deg, NORWAY.min_elevation_deg)
    lines = (norway / "designs.csv").read_text().splitlines()
    names = lines[0].split(",")
    assert len(lines) > 6
    for line in lines[1:]:
        row = dict(zip(names, line.split(","), strict=True))
        assert len(row["inclination_deg"]) <= 8 and len(row["plane_spacing_deg"]) <= 8
        design = next(
            design
            for height in read_search(norway).heights
            for kind in height.kinds
            for design in kind.designs
            if (str(design.num_sats), str(design.num_planes), design.kind)
            == (row["num_sats"], row["num_planes"], row["kind"])
            and design.orbit_height_km == float(row["orbit_height_km"])
        )
        assert float(row["inclination_deg"]) == design.inclination_deg
        verdict = check_exactly(design.design(), whole_region, 1e-4)
        assert verdict.is_covered
        assert verdict.margin_lower_bound_deg == pytest.approx(float(row["margin_deg"]), abs=2e-4)


def test_the_configurations_hold_the_same_satellites(norway: Path) -> None:
    search = read_search(norway)
    zone = zone_of(NORWAY)
    names = {path.name for path in (norway / "designs").glob("*.toml")}
    assert len(names) == sum(len(height.designs) for height in search.heights)
    for height in search.heights:
        for kind in height.kinds:
            design = kind.designs[0]
            checked, simulated = (
                design.design().orbits(zone),
                orbits_from_config(simulation_of(NORWAY, design)),
            )
            for one, other in zip(checked, simulated, strict=True):
                turn = one.ascending_node_rad - other.ascending_node_rad
                along = one.argument_of_latitude_rad - other.argument_of_latitude_rad
                assert np.cos([turn, along]) == pytest.approx([1, 1], abs=1e-15)
                assert one.inclination_rad == other.inclination_rad
                assert one.radius_m == other.radius_m


def test_a_day_with_the_smallest_design_has_no_gap(norway: Path) -> None:
    config = load_config(norway / "smallest_design.toml")
    smallest = read_search(norway).smallest
    assert config.constellation == smallest.constellation()
    assert simulate(replace(config, duration_s=7200.0)).coverage.worst_coverage_pct == 100


def test_a_stopped_search_continues(norway: Path, tmp_path: Path) -> None:
    find_smallest(replace(NORWAY, orbit_heights_km=(1200.0,)), tmp_path / "part", num_threads=1)
    save_config(NORWAY, tmp_path / "part/config.toml")
    find_smallest(NORWAY, tmp_path / "part", num_threads=1)
    assert without_times(tmp_path / "part") == without_times(norway)


def test_a_search_that_is_out_of_time_keeps_what_is_proven_and_continues_later(
    norway: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The time is over when the smallest Star of the first height is known and the Deltas are at 30."""
    clock = SimpleNamespace(now=0.0)
    decide = search._decide

    def decided(zone: ZoneRequirement, orbit_height_m: float, layout: Layout):  # noqa: ANN202
        if isinstance(layout, DeltaLayout) and layout.num_planes * layout.sats_per_plane == 30:
            clock.now = 1000.0
        return decide(zone, orbit_height_m, layout)

    monkeypatch.setattr(
        progress, "time", SimpleNamespace(monotonic=lambda: clock.now, perf_counter=lambda: clock.now)
    )
    monkeypatch.setattr(search, "_decide", decided)
    save_config(NORWAY, tmp_path / "norway.toml")
    arguments = ["synthesize", "numerical", str(tmp_path / "norway.toml"), "--output", str(tmp_path / "part")]
    assert walkersim_main([*arguments, "--threads", "1", "--max-minutes", "1"]) == 0
    printed = capsys.readouterr().out
    assert "1200 km, Walker Delta: none of those searched with up to 29 satellites" in printed
    assert "1 orbit height was not searched." in printed
    assert "has a gap" not in printed

    stopped = read_search(tmp_path / "part")
    assert not stopped.is_finished and stopped.num_heights_finished == 0
    (height,) = stopped.heights
    assert height.answer_is == SMALLEST_SO_FAR and height.smallest.kind == "star"
    assert len(next(kind for kind in height.kinds if kind.kind == "star").designs) == 1
    assert (tmp_path / "part/smallest_design.toml").is_file()

    monkeypatch.undo()
    find_smallest(NORWAY, tmp_path / "part", num_threads=1)
    assert without_times(tmp_path / "part") == without_times(norway)


def test_only_a_kind_without_a_design_can_still_improve_the_answer(norway: Path) -> None:
    height = read_search(norway).heights[1]
    delta, star = height.kinds
    assert delta.designs[0].num_sats < star.designs[0].num_sats and height.answer_is == THE_SMALLEST
    size = star.designs[0].num_sats
    for searched_to, answer_is in (
        (0, SMALLEST_SO_FAR),
        (size - 2, SMALLEST_SO_FAR),
        (size - 1, THE_SMALLEST),
    ):
        running = replace(delta, designs=(), is_finished=False, searched_to=searched_to)
        assert replace(height, kinds=(running, star)).answer_is == answer_is
    looks_for_fewer_planes = replace(delta, is_finished=False)
    assert replace(height, kinds=(looks_for_fewer_planes, star)).answer_is == THE_SMALLEST


def test_the_users_of_a_design_stand_on_the_side_that_was_asked_for(tmp_path: Path) -> None:
    config = replace(NORWAY, orbit_heights_km=(1200.0,), kind="star")
    find_smallest(config, tmp_path, num_threads=1, side="south")
    assert load_config(tmp_path / "smallest_design.toml").latitude_range_deg == (-71.2, -58.0)
    find_smallest(config, tmp_path, num_threads=1, side="both")
    both = load_config(tmp_path / "smallest_design.toml")
    assert both.latitude_range_deg == (-71.2, 71.2)
    assert both.users.excluded_boxes[0].latitude_range_deg == (-58.0, 58.0)


def test_margins_that_were_not_looked_for_yet_are_looked_for_later(norway: Path, tmp_path: Path) -> None:
    config = replace(NORWAY, orbit_heights_km=(1200.0,), kind="star")
    find_smallest(config, tmp_path, num_threads=1)
    path = height_path(tmp_path, 1200)
    finished = path.read_text()
    assert '"has_best_margins": true' in finished
    path.write_text(finished.replace('"has_best_margins": true', '"has_best_margins": false'))
    assert find_smallest(config, tmp_path, num_threads=1).heights[0].has_best_margins


def test_another_question_does_not_mix_with_a_search(norway: Path) -> None:
    with pytest.raises(OtherSearchError, match="with another min_elevation_deg$"):
        find_smallest(replace(NORWAY, min_elevation_deg=25.0), norway)


def test_a_southern_band_has_the_designs_of_its_image_in_the_north(tmp_path: Path) -> None:
    config = replace(NORWAY, orbit_heights_km=(1200.0,), kind="star", latitude_range_deg=(-71.2, -58.0))
    south = find_smallest(config, tmp_path, num_threads=1)
    zone = ZoneRequirement((-71.2, -58.0), 20.0)
    assert check_exactly(south.smallest.design(), zone).is_covered
    assert load_config(tmp_path / "smallest_design.toml").latitude_range_deg == (-71.2, -58.0)


def test_what_is_printed_says_what_was_searched(norway: Path) -> None:
    search = read_search(norway)
    asked = question(NORWAY)
    assert "any number of planes" in asked and "every inclination from 0 to 90 degrees" in asked
    text = tables(search)
    assert "36 in 3" in text and "39 in 3" in text
    assert (
        "With still fewer planes, none of those searched with up to twice the fewest satellites covers."
        in text
    )
    said = meaning(search)
    assert "you allowed" not in said
    assert "Every design of those searched with fewer than 34 satellites, at any of the orbit heights" in said
    assert "34 satellites are enough as a Walker Delta" in first_answer(1200, search.heights[1].kinds[0])


def test_a_limit_that_a_person_set_is_named(tmp_path: Path) -> None:
    config = replace(NORWAY, orbit_heights_km=(1200.0,), kind="delta", max_num_planes=3)
    search = find_smallest(config, tmp_path, num_threads=1)
    assert [(design.num_sats, design.num_planes) for design in search.heights[0].designs] == [
        (36, 3),
        (40, 2),
    ]
    assert "up to 3 planes, as you asked" in question(config)
    assert "uses all 3 planes that you allowed. With more, fewer satellites may be enough." in meaning(search)
    assert "With 1 plane none of those searched covers, however many satellites it holds." in tables(search)


def test_nothing_found_is_said_with_its_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    config = SmallestSearchConfig(
        kind="delta",
        orbit_heights_km=EvenlySpaced(first=550, last=550, count=1),
        latitude_range_deg=(-90.0, 90.0),
        min_elevation_deg=30.0,
        max_num_planes=4,
    )
    save_config(config, tmp_path / "few.toml")
    arguments = ["synthesize", "numerical", str(tmp_path / "few.toml"), "--output", str(tmp_path / "out")]
    assert walkersim_main([*arguments, "--threads", "1"]) == 0
    printed = capsys.readouterr().out
    assert "No Walker Delta of those searched, with at most 4 orbital planes, covers the region." in printed
    assert "At 550 km that holds for any number of satellites." in printed
    assert (
        "no Walker Delta of those searched covers (however many satellites each plane holds)" in caplog.text
    )
    assert not (tmp_path / "out/designs.csv").exists()


def test_a_configuration_of_the_other_search_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    assert walkersim_main(["synthesize", "numerical", "regional_delta"]) == 1
    assert "regional_delta describes a grid search: use walkersim synthesize grid" in capsys.readouterr().err
    assert walkersim_main(["synthesize", "grid", "greenland"]) == 1
    assert "use walkersim synthesize numerical" in capsys.readouterr().err


def test_the_presets_ask_without_limits() -> None:
    for name in ("greenland", "arctic"):
        config = load_preset(name)
        assert config.kinds == ("delta", "star")
        assert config.max_num_planes is None and not config.has_inclination_limit


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"max_num_planes": 0}, "max_num_planes is 0, expected at least 1"),
        ({"inclination_range_deg": (60.0, 40.0)}, "expected .lowest, highest."),
        ({"inclination_range_deg": (60.0, 90.0), "kind": "star"}, "a Walker Star here is polar"),
        ({"inclination_range_deg": (0.0, 1.2)}, "radians"),
        ({"orbit_heights_km": (1.0,)}, "expected 100 km"),
        ({"min_elevation_deg": 89.9}, "at most 89.8 for a search over several orbit heights"),
        ({"kind": "polar"}, "expected one of 'delta', 'star', 'both'"),
    ],
)
def test_impossible_questions_are_refused(change: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        replace(NORWAY, **change)


def test_one_orbit_height_may_ask_for_an_elevation_near_the_zenith() -> None:
    assert replace(NORWAY, min_elevation_deg=89.9, orbit_heights_km=(1200.0,)).min_elevation_deg == 89.9


def test_starting_again_leaves_nothing_of_the_earlier_search(tmp_path: Path) -> None:
    config = replace(NORWAY, orbit_heights_km=(1200.0,), kind="star")
    find_smallest(config, tmp_path, num_threads=1)
    assert (tmp_path / "smallest_design.toml").is_file()
    never = replace(config, max_num_planes=1)  # one polar plane leaves a gap with any number of satellites
    assert find_smallest(never, tmp_path, num_threads=1, resume=False).smallest is None
    assert not (tmp_path / "smallest_design.toml").exists() and not (tmp_path / "designs.csv").exists()
    assert not list((tmp_path / "designs").glob("*.toml"))

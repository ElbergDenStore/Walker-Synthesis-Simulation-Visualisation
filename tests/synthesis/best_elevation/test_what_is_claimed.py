"""What a search for the best elevation claims where a limit, an undecided layout or a stop is the reason.

The questions are those with which a referee found sentences that were not true.
"""

import json
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from walkersim.config import BestElevationConfig, load_preset
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.synthesis.best_elevation import one_height, progress, search
from walkersim.synthesis.best_elevation.command import find_best_elevation
from walkersim.synthesis.best_elevation.report import BETWEEN_IS_OPEN, answer, meaning, tables
from walkersim.synthesis.best_elevation.result_files import read_search
from walkersim.synthesis.best_elevation.search_result import BestElevationResult
from walkersim.synthesis.smallest.best_angles import LayoutResult, UndecidedError, first_design
from walkersim.synthesis.smallest.layouts import Layout
from walkersim.synthesis.smallest.progress import TimeIsUpError

PAPER = (54 + 35 / 60, 83 + 40 / 60)
THREE_PLANES = BestElevationConfig(
    kind="both", orbit_heights_km=(1000.0,), latitude_range_deg=PAPER, num_sats=97, max_num_planes=3
)
GREENLAND = BestElevationConfig(
    kind="delta",
    orbit_heights_km=(1000.0,),
    latitude_range_deg=load_preset("greenland").latitude_range_deg,
    num_sats=23,
)


def doubt(monkeypatch: pytest.MonkeyPatch, num_planes: int, below_deg: float) -> None:
    """Make all layouts with so many planes impossible to decide below an elevation."""

    def decide(zone: ZoneRequirement, orbit_height_m: float, layout: Layout) -> LayoutResult:
        if layout.num_planes == num_planes and zone.min_elevation_deg < below_deg:
            raise UndecidedError("made undecided by the test")
        return first_design(zone, orbit_height_m, layout)

    monkeypatch.setattr(search, "first_design", decide)


def found_by(config: BestElevationConfig, folder: Path) -> BestElevationResult:
    return find_best_elevation(config, folder, num_threads=1)


def test_a_limit_of_planes_is_named_where_it_is_the_reason(tmp_path: Path) -> None:
    """97 satellites in 97 planes keep one at 27 degrees. It was said that 97 cannot be arranged at all."""
    with_more_planes = Design("delta", 1000e3, 75.94, num_planes=97, sats_per_plane=1, phasing=60)
    assert check_exactly(with_more_planes, ZoneRequirement(PAPER, 27.0)).is_covered
    (height,) = found_by(THREE_PLANES, tmp_path).heights
    assert height.best.design.num_sats == 96
    assert (height.uses_all, height.none_that_uses_all_reaches_deg) == (None, 0.0)
    said = answer(THREE_PLANES, height)
    assert "cannot" not in said
    assert (
        "No constellation of those searched, with exactly 97 satellites and at most 3 orbital planes, keeps "
        "a satellite above the horizon everywhere." in said
    )


def test_a_limit_of_planes_is_named_where_nothing_was_found(tmp_path: Path) -> None:
    config = replace(GREENLAND, latitude_range_deg=(-90.0, 90.0), num_sats=60, max_num_planes=1, kind="delta")
    (height,) = found_by(config, tmp_path).heights
    assert answer(config, height) == (
        "1000 km: No Walker Delta of those searched, with at most 60 satellites and at most 1 orbital plane, "
        "keeps a satellite above the horizon at every place and all times."
    )


def test_what_exactly_so_many_do_is_not_denied_if_it_is_undecided(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """23 satellites keep 9.66 degrees over Greenland, in 23 planes."""
    doubt(monkeypatch, num_planes=23, below_deg=9.68)
    (height,) = found_by(GREENLAND, tmp_path).heights
    assert height.uses_all is None and height.none_that_uses_all_reaches_deg > 9.6
    said = answer(GREENLAND, height)
    assert "With exactly 23 satellites, none was found that keeps" in said
    assert "could not be decided for all" in said
    limit_deg = height.none_that_uses_all_reaches_deg
    assert f"with exactly 23 satellites, reaches {limit_deg:.2f} degrees." in said


def test_planes_that_were_undecided_are_named_though_more_planes_do_better(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = replace(GREENLAND, num_sats=60)
    doubt(monkeypatch, num_planes=3, below_deg=20.48)  # the best with 3 planes is 20.46
    result = found_by(config, tmp_path)
    (height,) = result.heights
    planes = [rated.design.num_planes for rated in height.designs]
    assert 3 not in planes and min(planes) < 3 < max(planes)
    limit_deg = height.none_reaches_deg(3)
    assert limit_deg > 20
    assert (
        f"With up to 3 planes, none of those searched reaches {limit_deg:.2f} degrees. {BETWEEN_IS_OPEN}"
        in tables(result)
    )


def test_a_stop_while_only_exactly_so_many_are_open_leaves_the_answer_standing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stop(*arguments: object) -> None:
        raise TimeIsUpError

    config = replace(GREENLAND, num_sats=45, max_num_planes=3)
    with monkeypatch.context() as patched:
        patched.setattr(one_height, "_best_with_exactly", stop)
        stopped = find_best_elevation(config, tmp_path, num_threads=1, max_minutes=100)
    (height,) = stopped.heights
    assert height.best.design.num_sats < 45 and height.is_answered and not height.is_finished
    said = f"{answer(config, height)}\n{meaning(stopped)}"
    assert f"reaches {height.none_reaches_deg():.2f} degrees" in said
    assert "The search was stopped before it was known what exactly 45 satellites can do." in said
    assert "a higher elevation may be possible." not in answer(config, height)
    assert "numbers of planes that were not settled" not in said
    assert "only the best with exactly 45 satellites was still open." in said


@pytest.mark.parametrize("kind", ["delta", "both"])
def test_a_search_killed_before_it_wrote_that_a_kind_is_finished_goes_on_rightly(
    tmp_path: Path, kind: str
) -> None:
    """The last number of planes was written, and the process died before the next writing."""
    config = replace(GREENLAND, kind=kind)
    (whole,) = found_by(config, tmp_path).heights
    (path,) = (tmp_path / "heights").glob("*.json")
    written = json.loads(path.read_text(encoding="utf-8"))
    for one in written["kinds"]:
        one["answer"]["planes_settled"] = config.num_sats
    written |= {"is_finished": False, "uses_all": None, "none_that_uses_all_reaches_deg": 0.0}
    path.write_text(json.dumps(written), encoding="utf-8")
    assert not read_search(tmp_path).heights[0].is_answered

    (again,) = found_by(config, tmp_path).heights
    assert again.is_finished and again.is_answered
    assert [one.answer for one in again.kinds] == [one.answer for one in whole.kinds]
    assert (again.uses_all, again.none_that_uses_all_reaches_deg) == (
        whole.uses_all,
        whole.none_that_uses_all_reaches_deg,
    )
    assert "90.00" not in answer(config, again)


def test_no_stored_number_claims_a_proof_that_was_not_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """0 is said to mean that exactly so many satellites are proven to keep none above the horizon."""
    config = replace(GREENLAND, num_sats=9)
    begun = one_height.nothing_known(config, 1000.0, {})
    assert begun.none_that_uses_all_reaches_deg == search.HIGHEST_deg
    for num_planes in range(1, 10):
        doubt(monkeypatch, num_planes, below_deg=0.03)
    (height,) = found_by(config, tmp_path).heights
    assert height.best is None and height.none_reaches_deg() > 0
    assert height.none_that_uses_all_reaches_deg == height.none_reaches_deg()


def test_what_a_group_had_found_when_the_time_was_over_is_found_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The time is over in the middle of the 4 planes of 14, as soon as one of these layouts does better."""
    config = replace(GREENLAND, num_sats=56, max_num_planes=4)
    whole = found_by(config, tmp_path / "whole").heights[0].best
    clock, found = SimpleNamespace(now=0.0), []
    settle = search._settle

    def settled(asked: ZoneRequirement, orbit_height_m: float, layout: Layout) -> object:
        result = settle(asked, orbit_height_m, layout)
        if result.best is not None and (layout.num_planes, layout.sats_per_plane) == (4, 14):
            clock.now = 1e9
            found.append(result.best)
        return result

    with monkeypatch.context() as patched:
        patched.setattr(search, "_settle", settled)
        patched.setattr(
            progress, "time", SimpleNamespace(monotonic=lambda: clock.now, perf_counter=time.perf_counter)
        )
        stopped = find_best_elevation(config, tmp_path / "part", num_threads=1, max_minutes=1)
    (height,) = stopped.heights
    assert height.planes_settled == 3 and len(found) == 1
    assert height.best.min_elevation_deg < found[0].min_elevation_deg  # which the file does not have
    assert found_by(config, tmp_path / "part").heights[0].best == whole


def test_a_best_elevation_of_a_kind_is_proven_only_if_nothing_was_undecided(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = replace(GREENLAND, num_sats=30)
    (height,) = found_by(config, tmp_path / "decided").heights
    assert height.has_proven_best and height.every_line_is_best and height.kinds[0].answer.has_proven_best
    doubt(monkeypatch, height.best.design.num_planes, below_deg=height.best.min_elevation_deg + 0.5)
    (height,) = found_by(config, tmp_path / "doubtful").heights
    assert not height.has_proven_best and not height.kinds[0].answer.has_proven_best
    assert height.every_line_is_best  # each for its own number of planes, which is fewer than the undecided
    assert [limit.elevation_deg for limit in height.open_limits] == [height.none_reaches_deg()]

"""The test with SGP4 after a search: real small searches, what they write, and what the command says."""

import json
import re
import shutil
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from walkersim.config import SmallestSearchConfig, load_config, save_config
from walkersim.propagation import sgp4_propagator, walker_delta_orbits
from walkersim.synthesis.smallest import command
from walkersim.synthesis.smallest.result_files import read_search
from walkersim.synthesis.smallest.sgp4_answer import ANSWER, DESIGN, Sgp4Answer, read_sgp4_answer
from walkersim.synthesis.smallest.sgp4_report import about_sgp4
from walkersim.synthesis.sweep_files import read_sweep

DENMARK = SmallestSearchConfig(
    kind="delta",
    orbit_heights_km=(1200.0,),
    latitude_range_deg=(54.6, 57.8),
    min_elevation_deg=10.0,
    max_num_planes=4,
    test_with_sgp4=True,
)


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder of a search with its test."""
    folder = tmp_path_factory.mktemp("searches") / "denmark"
    command.find_smallest(DENMARK, folder, num_threads=2)
    return folder


@pytest.fixture(scope="module")
def answer(folder: Path) -> Sgp4Answer:
    return read_sgp4_answer(folder)


def test_the_answer_says_what_was_tested(folder: Path, answer: Sgp4Answer) -> None:
    search = read_search(folder)
    assert answer.proven_num_sats == search.smallest.num_sats and answer.is_proven_smallest
    assert (answer.num_places, answer.num_moments, answer.num_start_times) == (2146, 3 * 2147, 3)
    assert round(answer.num_days, 1) == 16.4
    (grid,) = answer.grids
    stored = read_sweep(folder / "sgp4/delta")
    assert grid.sizes == (stored.config.min_num_sats, answer.design.num_sats)
    assert grid.num_designs == stored.altitudes[0].stages[0].num_entered
    # The design was looked at from all places at all moments, in the last stage alone.
    assert stored.altitudes[0].stages[-1].num_samples >= answer.num_places * answer.num_moments


def test_the_design_can_be_simulated_with_sgp4(folder: Path, answer: Sgp4Answer) -> None:
    simulation = load_config(folder / DESIGN)
    assert simulation.propagator == "sgp4"
    assert simulation.constellation.num_sats == answer.design.num_sats
    assert simulation.constellation.inclination_deg == answer.design.inclination_deg


def test_the_same_search_again_takes_what_is_there(
    folder: Path, answer: Sgp4Answer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("walkersim.synthesis.sweep.gridsearch", None)  # which would fail if it were asked
    command.find_smallest(DENMARK, folder, num_threads=1)
    assert read_sgp4_answer(folder) == answer


def test_an_answer_from_before_random_moments_says_even_ones_until_it_is_made_again(
    folder: Path, answer: Sgp4Answer, tmp_path: Path
) -> None:
    old = tmp_path / "old"
    shutil.copytree(folder, old)
    values = json.loads((old / ANSWER).read_text(encoding="utf-8"))
    del values["moment_layout"]
    (old / ANSWER).write_text(json.dumps(values), encoding="utf-8")
    grid = old / "sgp4/delta/config.toml"
    older = re.sub(r"(?m)^(moment_layout|closer_look) .*\n", "", grid.read_text(encoding="utf-8"))
    grid.write_text(older, encoding="utf-8")

    stored = read_sgp4_answer(old)
    assert stored == replace(answer, moment_layout="even")
    assert "6,441 evenly spaced moments" in about_sgp4(read_search(old), stored)
    # The same search again does not take the old test for one with random moments.
    command.find_smallest(DENMARK, old, num_threads=1)
    assert read_sgp4_answer(old) == answer
    assert 'moment_layout = "random"' in grid.read_text(encoding="utf-8")  # written by a search made anew


def test_the_command_never_says_that_sgp4_proves(
    tmp_path: Path, folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command.main([str(folder / "config.toml"), "--output", str(folder), "--threads", "1"]) == 0
    said = capsys.readouterr().out.partition("With SGP4 at 1200 km")[2]
    assert "no gap was found at 2,146 places and 6,441 random moments" in said
    assert "evidence, not proof" in said
    for sentence in re.split(r"(?<=\.)\s", said):
        if "proven" in sentence:
            assert "circles" in sentence, sentence


def test_the_report_says_what_was_looked_at_and_what_was_not(folder: Path, answer: Sgp4Answer) -> None:
    def said(**other: object) -> str:
        return about_sgp4(read_search(folder), replace(answer, **other))

    text = said()
    assert "A closer look at one repeat of its pattern found the highest satellite nowhere lower" in text
    assert "in steps of 0.125" in text and "was not among them" not in text and "may pass" not in text
    assert "in 30 planes, was not among them" in said(proven_num_planes=30)
    assert "Walker Stars were not tested" in said(kinds_not_tested=("star",))
    (grid,) = answer.grids
    only_one_size = replace(grid, sizes=(answer.design.num_sats,) * 2)
    assert f"Fewer than {answer.design.num_sats} satellites were not tested" in said(grids=(only_one_size,))
    nothing = said(design=None, on_circles=None, lowest_elevation_deg=None)
    assert "Every design that was tested has a gap" in nothing and "no gap was found" not in nothing
    gap = replace(answer.on_circles, outcome="has a gap", latitude_deg=-55.0, best_elevation_deg=9.99996)
    assert "55.00 degrees from the equator the highest satellite stands at 9.99996 degrees" in said(
        on_circles=gap
    )


def test_the_lowest_point_found_is_above_the_limit_and_that_of_the_design(answer: Sgp4Answer) -> None:
    assert answer.lowest_elevation_deg >= DENMARK.min_elevation_deg
    # On circles the same design is proven; its lowest point there is within what SGP4 can move it.
    assert abs(answer.lowest_elevation_deg - answer.on_circles.best_elevation_deg) < 0.5


def test_a_finished_search_can_be_tested_afterwards(
    tmp_path: Path, answer: Sgp4Answer, monkeypatch: pytest.MonkeyPatch
) -> None:
    without = replace(DENMARK, test_with_sgp4=False)
    command.find_smallest(without, tmp_path / "s", num_threads=1)
    assert read_sgp4_answer(tmp_path / "s") is None
    monkeypatch.setattr(command, "KindAtHeight", None)  # which would fail if a size were searched again
    command.find_smallest(DENMARK, tmp_path / "s", num_threads=1)
    assert read_sgp4_answer(tmp_path / "s") == answer
    assert load_config(tmp_path / "s/config.toml").test_with_sgp4


def test_starting_again_deletes_the_grids_too(tmp_path: Path) -> None:
    old = tmp_path / "s/sgp4/star/altitudes/1200km.json"
    old.parent.mkdir(parents=True)
    save_config(DENMARK, tmp_path / "s/config.toml")
    old.touch()
    command.find_smallest(DENMARK, tmp_path / "s", num_threads=1, resume=False, max_minutes=1e-9)
    assert not old.exists()


def test_a_search_that_was_stopped_is_not_tested(tmp_path: Path) -> None:
    search = command.find_smallest(DENMARK, tmp_path / "s", num_threads=1, max_minutes=1e-9)
    assert not search.is_finished and not (tmp_path / "s" / ANSWER).exists()


def test_more_than_one_in_view_cannot_be_tested() -> None:
    with pytest.raises(ValueError, match="test_with_sgp4"):
        replace(DENMARK, min_satellites_in_view=2)


@pytest.mark.parametrize(("height_km", "inclination_deg"), [(1000, 75.0), (550, 53.0)])
def test_the_height_over_a_place_on_the_orbit_never_changes(height_km: float, inclination_deg: float) -> None:
    """What the length of the test rests on: lower in the north, higher in the south, and the same later."""
    orbits = walker_delta_orbits(height_km * 1e3, inclination_deg, 3, 4, 1)
    propagator = sgp4_propagator(orbits, datetime(2025, 6, 1, tzinfo=UTC))
    rises_km = []
    for day in (0, 16, 120):
        positions_m = propagator.positions_ecef(day * 86_400 + np.arange(0, 7000, 20.0))
        radius_m = np.linalg.norm(positions_m, axis=2)
        sine = positions_m[..., 2] / radius_m
        above_km = (radius_m - 6_378_137) / 1e3 - height_km
        rises_km.append(
            [above_km[sine > 0.99 * sine.max()].mean(), above_km[sine < 0.99 * sine.min()].mean()]
        )
    north_km, south_km = rises_km[0]
    assert -7.6 < north_km < -6.5 and 4 < south_km < 7.6
    np.testing.assert_allclose(rises_km, [rises_km[0]] * 3, atol=0.02)

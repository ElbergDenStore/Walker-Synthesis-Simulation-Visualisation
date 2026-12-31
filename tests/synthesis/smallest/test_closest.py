"""The design with fewer satellites that comes closest to covering, against designs tried one by one."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.cli import main
from walkersim.config import SmallestSearchConfig, save_config
from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.synthesis.smallest.closest import STEP_deg, closest_design
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, layouts_of_size

DENMARK = ZoneRequirement((54.6, 57.8), 20.0)
HEIGHT_m = 1200e3
FAMILIES = {"delta": DeltaFamily((0.0, 90.0)), "star": STAR_FAMILIES["half-stagger"]}


@pytest.mark.parametrize(("kind", "fewer_than"), [("delta", 28), ("star", 48)])
def test_no_smaller_design_that_is_tried_comes_closer(kind: str, fewer_than: int) -> None:
    family = FAMILIES[kind]
    closest = closest_design(DENMARK, HEIGHT_m, [family], fewer_than)
    assert closest.design.num_planes * closest.design.sats_per_plane < fewer_than
    assert closest.guaranteed_elevation_deg < 20 and closest.num_undecided == 0
    # It covers with what it guarantees, and not with more.
    at_most = replace(DENMARK, min_elevation_deg=closest.guaranteed_elevation_deg - 0.01)
    assert check_exactly(closest.design, at_most).is_covered

    random = np.random.default_rng(1)
    layouts = [one for size in range(fewer_than - 4, fewer_than) for one in layouts_of_size(size, family)]
    tried_deg = []
    for layout in layouts:
        first_deg, last_deg = layout.angle_ranges_deg.T
        for share in random.random((30, 3)):
            design = layout.at(HEIGHT_m, first_deg + share * (last_deg - first_deg))
            tried_deg.append(check_exactly(design, DENMARK, 0.01).best_elevation_deg)
    assert max(tried_deg) <= closest.guaranteed_elevation_deg + STEP_deg


def test_of_two_kinds_it_is_the_better_one() -> None:
    each = [
        closest_design(DENMARK, HEIGHT_m, [one], 28).guaranteed_elevation_deg for one in FAMILIES.values()
    ]
    both = closest_design(DENMARK, HEIGHT_m, list(FAMILIES.values()), 28)
    assert both.guaranteed_elevation_deg == pytest.approx(max(each), abs=STEP_deg)


def test_for_two_satellites_in_view_the_second_highest_decides() -> None:
    twice = replace(DENMARK, min_satellites_in_view=2)
    closest = closest_design(twice, HEIGHT_m, [FAMILIES["delta"]], 45)
    assert check_exactly(closest.design, twice).best_elevation_deg < 20
    assert check_exactly(closest.design, DENMARK).best_elevation_deg > closest.guaranteed_elevation_deg


def test_so_few_that_nothing_comes_near_have_no_answer() -> None:
    assert closest_design(DENMARK, 300e3, list(FAMILIES.values()), 5) is None


def test_the_command_takes_a_search_without_a_grid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = SmallestSearchConfig(
        kind="both", orbit_heights_km=(1200.0,), latitude_range_deg=(54.6, 57.8), min_elevation_deg=20.0
    )
    save_config(config, tmp_path / "config.toml")
    command = ["synthesize", "nearest-miss", str(tmp_path), "--orbit-height-km", "1200", "--plain"]
    assert main([*command, "--fewer-than", "28", "--output", str(tmp_path / "miss")]) == 0
    miss = json.loads((tmp_path / "miss/nearest_miss.json").read_text(encoding="utf-8"))
    assert miss["num_sats"] < 28 and miss["best_elevation_deg"] < miss["min_elevation_deg"] == 20
    assert (tmp_path / "miss/Gap.png").is_file()
    capsys.readouterr()
    assert main([*command[:-1], "--fewer-than", "3"]) == 1
    assert "no design with fewer than 3 satellites comes near to covering" in capsys.readouterr().err

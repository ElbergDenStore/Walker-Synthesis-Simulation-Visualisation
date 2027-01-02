"""The nearest miss of a search without a grid, against designs tried one by one."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from walkersim.cli import main
from walkersim.config import SmallestSearchConfig, save_config
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.plotting.nearest_miss import closest_design
from walkersim.synthesis.best_elevation.search import STEP_deg
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, DeltaFamily, layouts_of_size

DENMARK = ZoneRequirement((54.6, 57.8), 20.0)
HEIGHT_m = 1200e3
FAMILIES = {"delta": DeltaFamily((0.0, 90.0)), "star": STAR_FAMILIES["half-stagger"]}


def lowest_deg(design: Design, zone: ZoneRequirement = DENMARK) -> float:
    """Return how high the deciding satellite stands at the worst place and moment of a design."""
    return check_exactly(design, zone).best_elevation_deg


@pytest.mark.parametrize(("kind", "fewer_than"), [("delta", 28), ("star", 48)])
def test_no_smaller_design_tried_comes_closer(kind: str, fewer_than: int) -> None:
    family = FAMILIES[kind]
    closest = closest_design(DENMARK, HEIGHT_m, [family], fewer_than)
    assert closest.num_planes * closest.sats_per_plane < fewer_than
    assert check_exactly(closest, DENMARK).has_gap

    random = np.random.default_rng(1)
    layouts = [one for size in range(fewer_than - 4, fewer_than) for one in layouts_of_size(size, family)]
    tried_deg = []
    for layout in layouts:
        first_deg, last_deg = layout.angle_ranges_deg.T
        for share in random.random((30, 3)):
            design = layout.at(HEIGHT_m, first_deg + share * (last_deg - first_deg))
            tried_deg.append(lowest_deg(design))
    assert max(tried_deg) <= lowest_deg(closest) + 2 * STEP_deg


def test_of_two_kinds_it_is_the_better_one() -> None:
    families = list(FAMILIES.values())
    *each, both = [
        lowest_deg(closest_design(DENMARK, HEIGHT_m, some, 28))
        for some in ([families[0]], [families[1]], families)
    ]
    assert both == max(each)


def test_for_two_satellites_in_view_the_second_highest_decides() -> None:
    twice = replace(DENMARK, min_satellites_in_view=2)
    closest = closest_design(twice, HEIGHT_m, [FAMILIES["delta"]], 45)
    assert lowest_deg(closest, twice) < 20 < lowest_deg(closest)


def test_so_few_that_nothing_comes_near_have_no_answer() -> None:
    with pytest.raises(ValueError, match="fewer than 5 satellites comes near"):
        closest_design(DENMARK, 300e3, list(FAMILIES.values()), 5)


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

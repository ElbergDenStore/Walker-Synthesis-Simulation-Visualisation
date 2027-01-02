"""The designs of a search as they are stated, and its figure."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from tests.plotting.test_save import png_size_px
from walkersim.cli import main
from walkersim.config import (
    SimulationConfig,
    SmallestSearchConfig,
    SynthesisConfig,
    load_config,
    load_preset,
)
from walkersim.config.result_folder import SEARCH, content_of
from walkersim.exact_coverage.exact_check import Design, find_gap
from walkersim.plotting.stated_search import read_stated_designs
from walkersim.synthesis.candidates import zone_of
from walkersim.synthesis.smallest.command import find_smallest
from walkersim.synthesis.sweep import sweep


def small_search(kind: str, heights_km: tuple[float, ...]) -> SynthesisConfig:
    """Return the preset with few planes and inclinations: about a second."""
    preset = load_preset("regional_delta" if kind == "delta" else "star")
    inclinations = replace(preset.inclination_deg, count=8) if kind == "delta" else preset.inclination_deg
    ranges = {"num_planes_range": (3, 5), "sats_per_plane_range": (12, 18), "min_num_sats": 45}
    return replace(preset, orbit_heights_km=heights_km, inclination_deg=inclinations, **ranges)


@pytest.fixture(params=["delta", "star"])
def search(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    folder = tmp_path / "search"
    sweep(small_search(request.param, (1000.0, 1200.0)), folder)
    assert main(["synthesize", "designs", str(folder)]) == 0
    return folder


def test_every_stated_design_covers_as_it_is_printed(search: Path) -> None:
    config = load_config(search / "config.toml")
    designs = read_stated_designs(search)
    assert [design.orbit_height_km for design in designs] == [1000, 1200]
    for design in designs:
        height_m, inclination_deg = design.orbit_height_km * 1e3, float(design.inclination_deg)
        layout = (design.num_planes, design.sats_per_plane, design.phasing)
        assert find_gap(Design(config.kind, height_m, inclination_deg, *layout), zone_of(config)).is_covered
        assert design.margin_deg >= 0


def test_each_design_is_also_a_simulation_that_never_loses_a_user(search: Path, tmp_path: Path) -> None:
    config = load_config(search / "smallest_design.toml")
    assert isinstance(config, SimulationConfig)
    assert config == load_config(search / "designs/1200km.toml")
    assert config.constellation.inclination_deg == float(read_stated_designs(search)[1].inclination_deg)
    run = tmp_path / "run"
    assert main(["simulate", str(search / "designs/1000km.toml"), "--output", str(run)]) == 0
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))["summary"]
    assert summary["worst_coverage_pct"] == 100


def test_the_figure_goes_into_the_folder_which_stays_a_search(search: Path) -> None:
    assert main(["figure", "search", str(search)]) == 0
    figure = search / "figures/Smallest_Constellations.png"
    assert png_size_px(figure) == (1800, 1200)
    sidecar = json.loads(figure.with_suffix(".json").read_text(encoding="utf-8"))
    assert sidecar["command"] == f"walkersim figure search {search}"
    assert content_of(search) == SEARCH


def test_one_height_has_a_table_and_no_figure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sweep(small_search("delta", (1200.0,)), tmp_path / "search")
    assert main(["synthesize", "designs", str(tmp_path / "search")]) == 0
    assert main(["figure", "search", str(tmp_path / "search")]) == 0
    assert "Skipped Smallest_Constellations.png" in capsys.readouterr().out
    assert not (tmp_path / "search/figures").exists()


def test_a_search_without_a_design_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = replace(small_search("delta", (500.0,)), num_planes_range=(3, 3), min_num_sats=0)
    sweep(config, tmp_path / "search")
    assert main(["synthesize", "designs", str(tmp_path / "search")]) == 0
    assert "found no design" in capsys.readouterr().out
    assert read_stated_designs(tmp_path / "search") == []


def test_a_sampled_search_states_no_margin(tmp_path: Path) -> None:
    sampled = replace(small_search("delta", (1200.0,)), verification="sampled", num_start_times=1)
    sweep(sampled, tmp_path / "search")
    assert main(["synthesize", "designs", str(tmp_path / "search")]) == 0
    (design,) = read_stated_designs(tmp_path / "search")
    assert design.margin_deg is None
    stored = json.loads((tmp_path / "search/altitudes/1200km.json").read_text(encoding="utf-8"))["passing"]
    assert float(design.inclination_deg) in [passing["inclination_deg"] for passing in stored]


def test_a_folder_of_something_else_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "letter.txt").write_text("hello")
    assert main(["synthesize", "designs", str(tmp_path)]) == 1
    assert "Give the folder of a search" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["figure", "search", str(tmp_path)])


def test_a_search_without_a_grid_shows_both_kinds(tmp_path: Path) -> None:
    config = SmallestSearchConfig(
        kind="both", orbit_heights_km=(1100, 1200), latitude_range_deg=(58, 71.2), min_elevation_deg=20
    )
    find_smallest(config, tmp_path / "search", num_threads=1)
    assert main(["figure", "search", str(tmp_path / "search")]) == 0
    figure = tmp_path / "search/figures/Smallest_Constellations.png"
    assert png_size_px(figure) == (1800, 1200)
    sidecar = json.loads(figure.with_suffix(".json").read_text(encoding="utf-8"))
    assert sidecar["config"]["kind"] == "both"

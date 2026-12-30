"""The command `walkersim figure`: its list, its messages, and the files of every figure."""

import json
import re
import urllib.error
from pathlib import Path

import pytest
from cartopy.io import shapereader

from tests.plotting.figures.population_raster import write_population_raster
from tests.plotting.figures.small_runs import shrink_report_runs
from tests.plotting.test_save import png_size_px
from tests.plotting.test_viewer import reason_not_to_draw
from walkersim.cli import main
from walkersim.plotting.figures import FIGURES

PAPER_PLACES = [f"Paper Fig. {number}" for number in ("5", "6", "7", "8a", "8b", "8c", "9", "10", "11")] + [
    f"Paper Table {number}" for number in range(1, 6)
]
# The labels of the report's figures and of the tables that come from the code. The message below the
# list names the others: drawings, copied images, and tables from elsewhere.
REPORT_LABELS = """
    fig:roi fig:delta_across_altitude_inclination fig:delta_across_altitude_architectures
    fig:delta_across_altitudes_planes fig:delta_across_altitudes_phasing tab:walker_comparison
    fig:delta_1000 fig:star_1000 fig:delta_700 fig:star_700 fig:star_coverage_1000 fig:delta_coverage_1000
    fig:coverage_gap_1 fig:coverage_gap_2 fig:coverage_gap_3 fig:seam_track_bowing fig:seam_gc_gap
    fig:inclined_walker_star fig:steering_loss fig:elevation_hist fig:20GHzAttenuation
    fig:elevation_frequency fig:fullbeams fig:zoombeams fig:pop_density fig:ue_population fig:ue_uniform
    fig:cdf_population fig:cdf_uniform fig:satellite_utilization fig:full_fov fig:zoom_fov
    fig:BeamWorstFRF1 fig:BeamWorstFRF3 fig:antenna fig:altitude_time fig:altitude_latitude tab:propagator
    fig:gain_altitude fig:coverage_area_zoom fig:coverage_area_wide fig:power_budget
""".split()
AVAILABLE_FIGURES = {
    "orbit-altitude": "WGS84",
    "region-map": "roi",
    "walker-star-analytical": "Optimal-Walker-Star",
    "gridsearch-planes": "num_plane_sats_per_plane",
    "gridsearch-inclination": "inclination",
    "gridsearch-phasing": "phasing",
    "delta-vs-star": "Comparison_Delta_Star",
    "coverage-vs-population": "Coverage_vs_Population_1000km",
    "delta-inclination": "Delta_Inclination_vs_Altitude",
    "delta-architecture": "Delta_Architecture_Map",
    "delta-planes": "Delta_Planes_vs_Altitude",
    "delta-phasing": "Delta_Phasing_vs_Altitude",
    "constellation-delta-1000": "delta_1000",
    "constellation-star-1000": "star_1000",
    "constellation-delta-700": "delta_700",
    "constellation-star-700": "star_700",
    "seam-tracks": "seam_track_bowing",
    "seam-gap": "seam_gc_gap_vs_latitude",
    "walker-star-inclined": "inclined_walker_star",
    "steering-loss": "SteeringLoss",
    "rain-map": "Map_P618_el20deg_f20.0GHz",
    "rain-aalborg": "p618_aalborg_freq_elevation",
    "beams-on-earth": "fullbeams",
    "beams-on-earth-zoom": "zoombeams",
    "population-density": "PopulationDensity",
    "array-pattern": "array_pattern",
    "mean-satellites-star": "star_coverage_1000",
    "mean-satellites-delta": "delta_coverage_1000",
    "elevation-histogram": "elevation_hist",
    "users-uniform": "ue_uniform",
    "users-population": "ue_population",
    "throughput-uniform": "cdf_uniform",
    "throughput-population": "cdf_population",
    "satellite-utilisation": "satellite_utilization",
    "beam-load": "full_fov",
    "beam-load-zoom": "zoom_fov",
    "interference-reuse-1": "BeamWorstFRF1",
    "interference-reuse-3": "BeamWorstFRF3",
    "coverage-gap-overview": "coverage_gap_1",
    "coverage-gap-zoom": "coverage_gap_2",
    "coverage-gap-closed": "coverage_gap_3",
    "propagator-altitude-time": "altitude_time",
    "propagator-altitude-latitude": "altitude_latitude",
    "tx-gain-altitude": "gain_altitude",
    "coverage-area": "coverage_area",
    "coverage-area-wide": "coverage_area_wide",
    "payload-power": "power_budget",
}
# The scale of Natural Earth's land that each map needs
LAND_SCALES = {
    "region-map": "50m",
    "rain-map": "50m",
    "beams-on-earth": "50m",
    "beams-on-earth-zoom": "10m",
    "population-density": "10m",
    "mean-satellites-star": "50m",
    "mean-satellites-delta": "50m",
    "users-uniform": "50m",
    "users-population": "50m",
}
DRAWN_BY_THE_VIEWER = ("constellation-", "coverage-gap-")
NEEDS_WORLDPOP = [
    "population-density",
    "users-population",
    "throughput-population",
    "satellite-utilisation",
    "beam-load",
    "beam-load-zoom",
]
AVAILABLE_TABLES = [
    "table-search-space",
    "table-filter-stages",
    "table-walker-comparison",
    "table-global-constellations",
    "table-propagators",
]


def skip_without_map_data(scale: str) -> None:
    try:
        shapereader.natural_earth(scale, "physical", "land")
    except (urllib.error.URLError, OSError) as error:
        pytest.skip(f"the Natural Earth coastlines are not on this machine and cannot be downloaded: {error}")


def test_the_list_has_every_figure_and_table_of_the_paper(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figure", "--list"]) == 0
    listed = capsys.readouterr().out
    for place in PAPER_PLACES:
        assert re.search(rf"{re.escape(place)}\b", listed), f"{place} is missing"
    assert all(name in listed for name in FIGURES)


def test_the_list_has_every_figure_of_the_report(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figure", "--list"]) == 0
    listed = capsys.readouterr().out.split()
    assert [label for label in REPORT_LABELS if label not in listed] == []


def test_the_list_says_what_an_unavailable_figure_needs(capsys: pytest.CaptureFixture[str]) -> None:
    main(["figure", "--list"])
    listed = capsys.readouterr().out
    assert all(entry.waits_for in listed for entry in FIGURES.values() if entry.maker is None)


def test_every_available_figure_has_a_smoke_test() -> None:
    # `run` draws the figures of a simulation folder; its smoke tests are in test_run_figures.py.
    available = {name for name, entry in FIGURES.items() if entry.maker} - {"run"}
    assert available == {*AVAILABLE_FIGURES, *AVAILABLE_TABLES}


@pytest.mark.parametrize("name", [name for name, entry in FIGURES.items() if entry.maker is None])
def test_a_figure_without_data_says_what_it_waits_for(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figure", name]) == 1
    assert capsys.readouterr().err == f"{name} is not available yet: it needs {FIGURES[name].waits_for}\n"


def test_every_available_entry_names_a_function() -> None:
    assert all(callable(entry.make_function()) for entry in FIGURES.values() if entry.maker)


@pytest.mark.parametrize(("name", "file_name"), AVAILABLE_FIGURES.items())
def test_command_writes_a_png_and_its_sidecar(
    name: str, file_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if name in LAND_SCALES:
        skip_without_map_data(LAND_SCALES[name])
    if name.startswith(DRAWN_BY_THE_VIEWER) and (reason := reason_not_to_draw()):
        pytest.skip(reason)
    shrink_report_runs(monkeypatch)
    if name in NEEDS_WORLDPOP:
        raster = write_population_raster(tmp_path / "people.tif", people_per_cell=5)
        monkeypatch.setenv("WALKERSIM_WORLDPOP_TIF", str(raster))

    output = tmp_path / "figures"
    assert main(["figure", name, "--output", str(output)]) == 0
    assert sorted(path.name for path in output.iterdir()) == [f"{file_name}.json", f"{file_name}.png"]
    assert png_size_px(output / f"{file_name}.png") == (1800, 1200)
    sidecar = json.loads((output / f"{file_name}.json").read_text(encoding="utf-8"))
    assert sidecar["command"].startswith(f"walkersim figure {name}")


@pytest.mark.parametrize("name", NEEDS_WORLDPOP)
def test_a_figure_without_the_population_raster_says_how_to_name_it(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("WALKERSIM_WORLDPOP_TIF", raising=False)
    with pytest.raises(SystemExit, match=f"^{name} needs the WorldPop raster.*WALKERSIM_WORLDPOP_TIF"):
        main(["figure", name, "--output", str(tmp_path)])


@pytest.mark.parametrize("name", AVAILABLE_TABLES)
def test_command_writes_a_table(name: str, tmp_path: Path) -> None:
    assert main(["figure", name, "--output", str(tmp_path)]) == 0
    text = (tmp_path / f"{name}.tex").read_text(encoding="utf-8")
    assert text.startswith(f"% Made by: walkersim figure {name}\n")
    assert "ROWS" not in text and "TIME_STEP" not in text


def test_output_goes_to_the_folder_figures_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["figure", "table-search-space"]) == 0
    assert (tmp_path / "figures/table-search-space.tex").is_file()


def test_the_command_in_the_sidecar_repeats_the_options(tmp_path: Path) -> None:
    arguments = ["figure", "orbit-altitude", "--orbit-height-km", "700", "--inclination-deg", "75"]
    assert main([*arguments, "--output", str(tmp_path)]) == 0
    sidecar = json.loads((tmp_path / "WGS84.json").read_text(encoding="utf-8"))
    assert sidecar["command"] == " ".join(["walkersim", *arguments])


def test_an_unknown_name_is_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["figure", "no-such-figure"])
    assert "no-such-figure" in capsys.readouterr().err

"""The command `walkersim figure`: its list, its messages, and the files of every figure."""

import json
import re
import urllib.error
from pathlib import Path

import pytest

from tests.plotting.test_save import png_size_px
from walkersim.cli import main
from walkersim.plotting.figures import FIGURES, region_map

PAPER_PLACES = [f"Paper Fig. {number}" for number in ("5", "6", "7", "8a", "8b", "8c", "9", "10", "11")] + [
    f"Paper Table {number}" for number in range(1, 6)
]
AVAILABLE_FIGURES = {
    "orbit-altitude": "WGS84",
    "region-map": "roi",
    "walker-star-analytical": "Optimal-Walker-Star",
    "delta-vs-star": "Comparison_Delta_Star",
    "coverage-vs-population": "Coverage_vs_Population_1000km",
}
AVAILABLE_TABLES = [
    "table-search-space",
    "table-filter-stages",
    "table-walker-comparison",
    "table-global-constellations",
]


def skip_without_map_data() -> None:
    try:
        region_map.land_file()
    except (urllib.error.URLError, OSError) as error:
        pytest.skip(f"the Natural Earth coastlines are not on this machine and cannot be downloaded: {error}")


def test_the_list_has_every_figure_and_table_of_the_paper(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figure", "--list"]) == 0
    listed = capsys.readouterr().out
    for place in PAPER_PLACES:
        assert re.search(rf"{re.escape(place)}\b", listed), f"{place} is missing"
    assert all(name in listed for name in FIGURES)


@pytest.mark.parametrize("name", [name for name, entry in FIGURES.items() if entry.maker is None])
def test_a_figure_without_data_says_what_it_waits_for(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["figure", name]) == 1
    assert capsys.readouterr().err == f"{name} is not available yet: it needs {FIGURES[name].waits_for}\n"


def test_every_available_entry_names_a_function() -> None:
    assert all(callable(entry.make_function()) for entry in FIGURES.values() if entry.maker)


@pytest.mark.parametrize(("name", "file_name"), AVAILABLE_FIGURES.items())
def test_command_writes_a_png_and_its_sidecar(name: str, file_name: str, tmp_path: Path) -> None:
    if name == "region-map":
        skip_without_map_data()
    assert main(["figure", name, "--output", str(tmp_path)]) == 0
    assert sorted(path.name for path in tmp_path.iterdir()) == [f"{file_name}.json", f"{file_name}.png"]
    assert png_size_px(tmp_path / f"{file_name}.png") == (1800, 1200)
    sidecar = json.loads((tmp_path / f"{file_name}.json").read_text(encoding="utf-8"))
    assert sidecar["command"].startswith(f"walkersim figure {name}")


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

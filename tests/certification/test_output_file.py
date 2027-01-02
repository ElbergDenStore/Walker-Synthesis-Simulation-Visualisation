"""`walkersim certify` never replaces or continues a file that was made in another way."""

import json
from pathlib import Path

import pytest

from walkersim.certification import command
from walkersim.certification.output_file import claim_output

SMALL_SEARCH = """
task = "synthesize"
kind = "star"
verification = "exact"
orbit_heights_km = [1200]
latitude_range_deg = [54.6, 83.7]
min_elevation_deg = {min_elevation_deg}
num_planes_range = [4, 4]
sats_per_plane_range = [11, 12]
inclination_deg = {{ first = 90, last = 90, count = 1 }}
target_num_candidates = 1
"""


def certify(folder: Path, min_elevation_deg: int = 20, star: str = "half-stagger") -> int:
    config = folder / "config.toml"
    config.write_text(SMALL_SEARCH.format(min_elevation_deg=min_elevation_deg))
    arguments = ["every-layout", str(config), "--within-ranges", "--star", star, "--threads", "1"]
    return command.main([*arguments, "--output", str(folder / "star.csv")])


def test_a_search_is_continued_only_with_the_same_settings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert certify(tmp_path) == 0
    made = (tmp_path / "star.csv").read_text()
    assert certify(tmp_path) == 0

    assert certify(tmp_path, min_elevation_deg=19) == 1
    assert "config.min_elevation_deg was 20" in capsys.readouterr().err
    assert certify(tmp_path, star="polar") == 1
    assert "star was half-stagger, not polar" in capsys.readouterr().err
    assert (tmp_path / "star.csv").read_text() == made


@pytest.mark.parametrize("name", ["star.csv", "star_layouts.csv"])
def test_a_file_of_something_else_is_left_alone(
    tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / name).write_text("a,b\n1,2\n")
    assert certify(tmp_path) == 1
    assert "no star.settings.json" in capsys.readouterr().err
    assert (tmp_path / name).read_text() == "a,b\n1,2\n"


def test_no_check_replaces_the_summary_of_a_search(tmp_path: Path) -> None:
    summary = tmp_path / "summary.json"
    summary.write_text("{}")
    assert command.main(["masks", "--output", str(summary)]) == 1
    assert summary.read_text() == "{}"


def test_every_setting_that_differs_is_named(tmp_path: Path) -> None:
    path = tmp_path / "counts.csv"
    claim_output(path, {"check": "counts", "config": {"limit": 20, "band": (54, 84)}})
    path.write_text("made")
    claim_output(path, {"check": "counts", "config": {"limit": 20, "band": (54, 84)}})
    with pytest.raises(FileExistsError, match=r"check was counts, not masks; config\.limit was 20, not 30"):
        claim_output(path, {"check": "masks", "config": {"limit": 30, "band": (54, 84)}})
    assert json.loads((tmp_path / "counts.settings.json").read_text())["check"] == "counts"

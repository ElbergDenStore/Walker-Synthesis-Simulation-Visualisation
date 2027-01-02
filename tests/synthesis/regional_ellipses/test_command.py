"""What `walkersim synthesize ellipses` does with tables that are there already. The searches themselves are
replaced: their results are tested elsewhere."""

from pathlib import Path

import pytest

from walkersim.orbit_history import csv_table
from walkersim.orbit_history.csv_table import read_rows
from walkersim.synthesis.regional_ellipses import command

REGIONS_ASKED = ("Denmark", "Greenland")


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace the questions by two quick ones, and return the list of the regions that were calculated."""
    calculated: list[str] = []

    def answer(region: str) -> list[dict[str, object]]:
        calculated.append(region)
        box = {"region": region, "west_deg": 0.0, "east_deg": 10.0, "orbit": "24 h, circle"}
        return [box | {"min_elevation_deg": elevation, "num_sats": 1} for elevation in (20.0, 40.0)]

    questions = {command._Key(region, 10.0, "24 h, circle", None): region for region in REGIONS_ASKED}
    monkeypatch.setattr(command, "_asked", lambda table, folder: (answer, questions))
    return calculated


def make(
    folder: Path, commit: str, monkeypatch: pytest.MonkeyPatch, *more: str, dirty: bool = False
) -> list[str]:
    """Run the command as if the code were at this commit, and return the lines above the table."""
    monkeypatch.setattr(csv_table, "git_state", lambda: {"commit": commit, "dirty": dirty})
    command.main(["--table", "fewest", "--processes", "1", "--output", str(folder), *more])
    lines = (folder / "fewest.csv").read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.startswith("#")][1:]


def test_an_empty_folder_gets_the_whole_table(asked, monkeypatch, tmp_path) -> None:
    assert make(tmp_path / "new", "aaa", monkeypatch) == ["# Commit: aaa"]
    assert asked == list(REGIONS_ASKED)
    rows = read_rows(tmp_path / "new/fewest.csv")
    assert [(row["region"], row["min_elevation_deg"]) for row in rows] == [
        (region, elevation) for region in REGIONS_ASKED for elevation in ("20.0", "40.0")
    ]


def test_a_table_that_lacks_nothing_is_not_touched(asked, monkeypatch, tmp_path, capsys) -> None:
    make(tmp_path, "aaa", monkeypatch, dirty=True)
    before = (tmp_path / "fewest.csv").read_bytes()
    asked.clear()
    assert make(tmp_path, "bbb", monkeypatch) == ["# Commit: aaa, with uncommitted changes"]
    assert (tmp_path / "fewest.csv").read_bytes() == before
    assert asked == []
    assert "nothing to calculate" in capsys.readouterr().out


def test_a_table_that_is_continued_names_the_commits_of_all_its_rows(asked, monkeypatch, tmp_path) -> None:
    make(tmp_path, "aaa", monkeypatch, "--region", "Greenland", dirty=True)
    assert asked == ["Greenland"]
    assert make(tmp_path, "bbb", monkeypatch) == [
        "# Earlier rows: commit aaa, with uncommitted changes",
        "# Commit: bbb",
    ]
    assert asked == ["Greenland", "Denmark"]
    assert [row["region"] for row in read_rows(tmp_path / "fewest.csv")][::2] == list(REGIONS_ASKED)


def test_a_table_that_is_continued_twice_keeps_every_commit(asked, monkeypatch, tmp_path) -> None:
    make(tmp_path, "aaa", monkeypatch, "--region", "Greenland")
    make(tmp_path, "bbb", monkeypatch)
    path = tmp_path / "fewest.csv"
    kept = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("Denmark")]
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    assert make(tmp_path, "ccc", monkeypatch) == [
        "# Earlier rows: commit aaa",
        "# Earlier rows: commit bbb",
        "# Commit: ccc",
    ]

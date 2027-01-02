import shutil

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.synthesis.regional.command import main


def test_a_table_can_be_made_for_one_region_from_stored_rows(tmp_path):
    shutil.copy(TABLES / "outlines.csv", tmp_path)
    options = ["--output", str(tmp_path), "--table", "edges", "--region", "Greenland", "--track", "13/1"]
    assert main(options) == 0
    made = read_rows(tmp_path / "edges.csv")
    stored = [
        row
        for row in read_rows(TABLES / "edges.csv")
        if (row["region"], row["track"]) == ("Greenland", "13/1")
    ]
    assert made == stored


def test_a_question_that_no_table_has_is_answered_with_a_message(tmp_path, capsys):
    shutil.copy(TABLES / "outlines.csv", tmp_path)
    assert main(["--output", str(tmp_path), "--table", "edges", "--region", "Uganda"]) == 1
    assert "No table has rows" in capsys.readouterr().err
    assert not (tmp_path / "edges.csv").exists()

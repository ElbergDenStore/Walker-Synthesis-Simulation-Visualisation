"""The command `walkersim simulate`."""

from pathlib import Path

import pytest

from walkersim.config import load_config, load_preset
from walkersim.results import load_run
from walkersim.simulate_command import main

EXAMPLE = Path(__file__).parents[1] / "configs/walker_star_ku_example.toml"


def test_example_file_runs_into_the_named_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(EXAMPLE), "--output", str(tmp_path / "run"), "--threads", "2"]) == 0
    run = load_run(tmp_path / "run")
    assert run.config == load_config(EXAMPLE)
    assert run.result.num_threads == 2
    output = capsys.readouterr().out
    assert "65 satellites, 100 users, 180 times" in output
    assert "mean_throughput_bit_s" in output


def test_preset_runs_into_the_folder_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["default_walker_delta"]) == 0
    assert load_run("runs/default_walker_delta").config == load_preset("default_walker_delta")

    assert main(["default_walker_delta"]) == 1
    assert main(["default_walker_delta", "--overwrite"]) == 0


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("no_such_preset", "unknown preset 'no_such_preset'"),
        ("no_such_file.toml", "No such file"),
        ("regional_delta", "describes a search, not a simulation"),
    ],
)
def test_a_wrong_name_is_explained(name: str, message: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([name]) == 1
    assert message in capsys.readouterr().err

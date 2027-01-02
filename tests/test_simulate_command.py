"""The command `walkersim simulate`."""

from dataclasses import replace
from pathlib import Path

import pytest

from tests.quick_presets import quick_preset
from walkersim.config import load_config, load_preset, save_config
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


def test_preset_runs_into_the_folder_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["default_walker_delta"]) == 0
    assert load_run("runs/default_walker_delta").config == load_preset("default_walker_delta")

    assert main(["default_walker_delta"]) == 1
    message = capsys.readouterr().err
    assert "--overwrite" in message and "--output DIR" in message
    assert main(["default_walker_delta", "--overwrite"]) == 0


@pytest.mark.parametrize("options", [[], ["--overwrite"]])
@pytest.mark.parametrize("content", ["a grid search", "files that are no result of walkersim (notes.txt)"])
def test_a_folder_with_something_else_is_left_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str, options: list[str]
) -> None:
    if content == "a grid search":
        save_config(load_preset("star"), tmp_path / "config.toml")
    else:
        (tmp_path / "notes.txt").write_text("mine", encoding="utf-8")
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert main(["default_walker_delta", "--output", str(tmp_path), *options]) == 1
    message = capsys.readouterr().err
    assert f"{tmp_path} holds {content}. Add --output DIR to write to another folder" in message
    assert "--overwrite" not in message
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("no_such_preset", "'no_such_preset' is no preset ("),
        ("no_such_file.toml", "there is no file no_such_file.toml"),
        ("regional_delta", "describes a grid search: use walkersim synthesize grid"),
    ],
)
def test_a_wrong_name_is_explained(name: str, message: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([name]) == 1
    assert message in capsys.readouterr().err


def test_an_impossible_number_of_threads_is_refused(tmp_path: Path, capsys) -> None:
    assert main(["default_walker_delta", "--output", str(tmp_path / "run"), "--threads", "0"]) == 1
    assert "the number of threads is 0, expected at least 1" in capsys.readouterr().err
    assert not (tmp_path / "run").exists()


def test_a_warning_says_why_nobody_is_covered(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    preset = quick_preset("default_walker_star")
    for changes, reason in (
        (
            {"inclination_deg": 10},
            "satellites serve latitudes up to 25.7 degrees, and the region",
        ),
        ({"num_planes": 1, "sats_per_plane": 1}, "check the number of satellites (1)"),
    ):
        constellation = replace(preset.constellation, **changes)
        save_config(replace(preset, duration_s=60, constellation=constellation), tmp_path / "empty.toml")
        assert main([str(tmp_path / "empty.toml"), "--output", str(tmp_path / "run"), "--overwrite"]) == 0
        message = capsys.readouterr().err
        assert "Warning: no user ever had a satellite" in message
        assert reason in message

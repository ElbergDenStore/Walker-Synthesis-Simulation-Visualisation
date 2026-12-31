"""The command line program `walkersim` passes its arguments to the right command."""

import pytest

from walkersim.cli import COMMANDS, main


def test_analytical_synthesis_gets_its_options(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["synthesize", "analytical", "--orbit-height-km", "1000"]) == 0
    last_line = capsys.readouterr().out.splitlines()[-1]
    assert last_line.split()[:4] == ["1000", "4", "16", "64"]


@pytest.mark.parametrize("name", COMMANDS)
def test_the_help_of_a_command_names_the_command(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        main([*name.split(), "--help"])
    assert stopped.value.code == 0
    assert capsys.readouterr().out.startswith(f"usage: walkersim {name}")


@pytest.mark.parametrize("arguments", [[], ["fly"], ["fly", "--help"]])
def test_an_unknown_command_shows_all_commands(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(arguments) == 2
    shown = capsys.readouterr().err
    assert all(name in shown for name in COMMANDS)


@pytest.mark.parametrize(
    ("typed", "problem"),
    [
        ("simulat default_walker_delta", "there is no command 'simulat'. Did you mean 'simulate'?"),
        (
            "synthesize numericl star",
            "no command 'synthesize numericl'. Did you mean 'synthesize numerical'?",
        ),
        ("sythesize explain runs/star", "no command 'sythesize'. Did you mean 'synthesize explain'?"),
        ("synthesize frob", "there is no command 'synthesize frob'."),
        ("synthesize tabel runs/star", "no command 'synthesize tabel'. Did you mean 'synthesize table'?"),
        ("sythesize frob", "there is no command 'sythesize'. Did you mean 'synthesize'?"),
        ("fly me to the moon", "there is no command 'fly'."),
    ],
)
def test_an_unknown_command_is_named_with_the_nearest_one(
    typed: str, problem: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(typed.split()) == 2
    assert capsys.readouterr().err.endswith(f"{problem}\n")


def test_help_is_not_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "usage: walkersim" in capsys.readouterr().out


def test_half_a_command_shows_the_commands_that_begin_so(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["synthesize"]) == 2
    without_help = capsys.readouterr().err
    assert main(["synthesize", "--help"]) == 0
    shown = capsys.readouterr().out
    assert shown.startswith("usage: walkersim synthesize COMMAND")
    assert "synthesize numerical" in shown and "atmosphere" not in shown
    assert without_help.startswith(shown)

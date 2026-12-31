"""The command line program `walkersim` passes its arguments to the right command."""

import pytest

from walkersim.cli import COMMANDS, main


@pytest.mark.parametrize("name", [name for name, command in COMMANDS.items() if command.function is None])
def test_a_missing_command_says_it_is_not_implemented(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(name.split()) == 1
    assert capsys.readouterr().err == f"walkersim {name}: not implemented yet\n"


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


@pytest.mark.parametrize("arguments", [[], ["fly"], ["synthesize"]])
def test_an_unknown_command_shows_all_commands(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(arguments) == 2
    shown = capsys.readouterr().err
    assert all(name in shown for name in COMMANDS)


def test_help_is_not_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "usage: walkersim" in capsys.readouterr().out

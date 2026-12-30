"""The command line program `walkersim`."""

import pytest

from walkersim.cli import main


@pytest.mark.parametrize("subcommand", ["simulate", "synthesize", "figure", "view"])
def test_subcommand_says_it_is_not_implemented(subcommand: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([subcommand]) == 1
    assert capsys.readouterr().err == f"walkersim {subcommand}: not implemented yet\n"

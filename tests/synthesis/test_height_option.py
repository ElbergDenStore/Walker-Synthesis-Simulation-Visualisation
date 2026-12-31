"""`--orbit-height-km` reads the same forms in every command."""

import argparse

import numpy as np
import pytest

from walkersim.cli import main
from walkersim.config import EvenlySpaced
from walkersim.synthesis.height_option import add_orbit_height_option, as_config_value


def heights_from(*words: str) -> list[float]:
    parser = argparse.ArgumentParser()
    add_orbit_height_option(parser, "heights")
    return parser.parse_args(["--orbit-height-km", *words]).orbit_height_km


@pytest.mark.parametrize(
    ("words", "heights_km"),
    [
        (["1000"], [1000]),
        (["500", "800", "1200"], [500, 800, 1200]),
        (["500:10:1200"], np.arange(500, 1201, 10).tolist()),
        (["550", "600:50:700"], [550, 600, 650, 700]),
    ],
)
def test_the_forms(words: list[str], heights_km: list[float]) -> None:
    assert heights_from(*words) == heights_km


def test_evenly_spaced_heights_equal_those_of_a_preset() -> None:
    assert as_config_value(heights_from("500:10:1200")) == EvenlySpaced(first=500, last=1200, count=71)
    assert as_config_value([1000]) == EvenlySpaced(first=1000, last=1000, count=1)
    assert as_config_value([550, 600, 1200]) == (550, 600, 1200)


@pytest.mark.parametrize("command", ["analytical", "numerical star", "explain folder --planes 4"])
@pytest.mark.parametrize(
    ("heights", "message"),
    [
        ("1", "1 is 1 km, expected 100 km to 50 000 km"),
        ("1000000", "1 000 000 km, expected 100 km to 50 000 km. Did you mean 1 000 000 m, which is 1_000?"),
        ("500:30:1000", "steps of 30 from 500 do not reach 1000"),
        ("500:0:1000", "do not reach"),
        ("500:1000", "is no orbit height"),
        ("star", "'star' is no orbit height. Give numbers in km such as 1000"),
    ],
)
def test_a_mistake_is_explained(command: str, heights: str, message: str, capsys) -> None:
    with pytest.raises(SystemExit):
        main(["synthesize", *command.split(), "--orbit-height-km", heights])
    assert message in " ".join(capsys.readouterr().err.split())

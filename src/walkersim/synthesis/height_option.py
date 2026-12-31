"""The command-line option `--orbit-height-km`, spelled the same in every command that takes orbit heights.

--orbit-height-km 1000
--orbit-height-km 500 800 1200
--orbit-height-km 500:10:1200
"""

import argparse
from collections.abc import Sequence

import numpy as np

from walkersim.config.plausible import ORBIT_HEIGHT
from walkersim.config.synthesis import EvenlySpaced
from walkersim.numerics import linspace


def add_orbit_height_option(parser: argparse.ArgumentParser, help: str, default: object = None) -> None:
    """Add the option. It gives a list of heights in km, or `default` if it is not used."""
    parser.add_argument(
        "--orbit-height-km",
        nargs="+",
        action=_OrbitHeights,
        default=default,
        metavar="H",
        help=f"{help}; one or more numbers, or FIRST:STEP:LAST",
    )


def as_config_value(heights_km: Sequence[float]) -> EvenlySpaced | tuple[float, ...]:
    """Return heights as `SynthesisConfig.orbit_heights_km` holds them: evenly spaced ones by their ends."""
    evenly = EvenlySpaced(first=heights_km[0], last=heights_km[-1], count=len(heights_km))
    return evenly if np.array_equal(evenly.values(), heights_km) else tuple(heights_km)


def parse_heights(text: str) -> list[float]:
    """Read `FIRST:STEP:LAST` or a single number, in km."""
    try:
        numbers = [float(part) for part in text.split(":")]
        first, step, last = numbers if len(numbers) != 1 else (numbers[0], 1.0, numbers[0])
    except ValueError:
        raise ValueError(
            f"{text!r} is no orbit height. Give numbers in km such as 1000, or a range such as 500:10:1200, "
            "and write the other arguments before this option"
        ) from None
    count = round((last - first) / step) + 1 if step else 0
    if count < 1 or not np.isclose(first + (count - 1) * step, last):
        raise ValueError(f"{text}: steps of {step:g} from {first:g} do not reach {last:g}")
    heights_km = linspace(first, last, count).tolist()
    for height_km in heights_km:
        if mistake := ORBIT_HEIGHT.mistake(height_km, "km"):
            raise ValueError(f"{height_km:_.15g} {mistake}")
    return heights_km


class _OrbitHeights(argparse.Action):
    """Joins the heights of all values given to the option in one list."""

    def __call__(self, parser, namespace, values, option_string=None) -> None:
        try:
            heights_km = [height_km for text in values for height_km in parse_heights(text)]
        except ValueError as error:
            raise argparse.ArgumentError(self, str(error)) from None
        setattr(namespace, self.dest, heights_km)

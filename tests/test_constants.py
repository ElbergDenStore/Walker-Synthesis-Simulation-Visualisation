"""The constants that the C++ core and the Python package both define have the same values."""

import re
from pathlib import Path

from walkersim import constants
from walkersim.coverage import NO_SATELLITE
from walkersim.link.beams import NO_BEAM

PHYSICS_FOLDER = Path(__file__).parents[1] / "src/core/physics"


def constants_in(header: str) -> dict[str, float]:
    """Return every `constexpr` number of a header by name. An expression may use the constants before it."""
    text = (PHYSICS_FOLDER / header).read_text(encoding="utf-8")
    values: dict[str, float] = {}
    for name, expression in re.findall(r"^constexpr [\w:]+ (\w+) = (.+);", text, re.MULTILINE):
        python_expression = expression.replace("std::numbers::pi", repr(3.141592653589793))
        values[name] = eval(python_expression, {"__builtins__": {}}, values)
    return values


def test_cpp_and_python_have_the_same_constants() -> None:
    in_cpp = constants_in("constants.hpp")
    assert len(in_cpp) >= 12  # the header was really read
    # Python has numpy.radians for this one.
    del in_cpp["RADIANS_PER_DEGREE"]
    assert in_cpp == {name: getattr(constants, name) for name in in_cpp}


def test_no_beam_and_no_satellite_have_the_same_mark() -> None:
    assert constants_in("beam_gain.hpp")["NO_BEAM"] == NO_BEAM
    assert constants_in("visibility.hpp")["NO_SATELLITE"] == NO_SATELLITE

"""Text that states an angle of a design states the design: nothing is lost by reading it back."""

import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import walkersim
from walkersim.angle_text import full_angle, latitude_text
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, find_gap

PACKAGE = Path(walkersim.__file__).parent


def test_an_angle_reads_back_as_the_same_number() -> None:
    for angle_deg in [90, 0, -0.5, 1e-7, 1e-300, 54 + 35 / 60, *np.linspace(70, 80, 111)]:
        text = full_angle(angle_deg)
        assert float(text) == angle_deg
        assert "e" not in text
    assert (full_angle(90.0), full_angle(76.9)) == ("90", "76.9")


def test_six_decimals_can_lose_a_design() -> None:
    zone = ZoneRequirement((54 + 35 / 60, 90), 20)
    design = Design("delta", 500_030, 80.82448057, 22, 8, 15)
    assert find_gap(design, zone).is_covered
    assert find_gap(replace(design, inclination_deg=80.824481), zone).has_gap
    assert find_gap(replace(design, inclination_deg=float(full_angle(80.82448057))), zone).is_covered


def test_a_latitude_is_not_rounded() -> None:
    texts = {54 + 35 / 60: "54°35'", 83 + 40 / 60: "83°40'", 90: "90°", -0.5: "-0°30'", 54.6011: "54.6011°"}
    assert {latitude_deg: latitude_text(latitude_deg) for latitude_deg in texts} == texts


ROUNDS = re.compile(
    r"""(inclination_deg|plane_spacing_deg|rotating_spacing_deg|min_latitude_deg|(south|north|nearest)_deg
    |inclination\.(first|last)|latitude_range_deg\[\d\])['"]?\]?:[^ }]*\}""",
    re.VERBOSE,
)
"""An angle of a design, or an edge of its region, with a number of digits in an f-string."""


@pytest.mark.parametrize(
    "code",
    [
        "{design.inclination_deg:.0f}",
        "{candidate['inclination_deg']:.2f}",
        "{orbit.inclination_deg:g}",
        "{south_deg:.1f}",
        "{sweeps[0].min_latitude_deg:>7.2f}",
    ],
)
def test_a_format_that_rounds_is_recognised(code: str) -> None:
    assert ROUNDS.search(code)


def test_nothing_in_the_package_rounds_an_angle_of_a_design_itself() -> None:
    """`full_angle` and `latitude_text` are for text, `as_printed` is for a table.

    Left out are the file of `as_printed`, and the certification, which writes files and not text.
    """
    offenders = [
        f"{path.relative_to(PACKAGE)}: {line.strip()}"
        for path in sorted(PACKAGE.rglob("*.py"))
        if path.name != "stated_design.py" and path.relative_to(PACKAGE).parts[0] != "certification"
        for line in path.read_text(encoding="utf-8").splitlines()
        if ROUNDS.search(line)
    ]
    assert not offenders, f"use walkersim.angle_text or walkersim.plotting.stated_design in {offenders}"

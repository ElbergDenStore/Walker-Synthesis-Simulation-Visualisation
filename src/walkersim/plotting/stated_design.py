"""How a design is written in a table or a title: so that it still covers when somebody types it in again.

Rounding can open a gap. The 176 satellites that cover the high latitudes from 500 km need an inclination of
80.82 degrees; at 81 degrees there is a hole of 0.1 degrees. So a table does not round an inclination itself:

    printed = as_printed(design, ZoneRequirement((0, 90), 20.0))
    printed.walker_notation, printed.inclination        # "525/21/8", "82.00"

`as_printed` rounds as far as the exact check still proves that the design covers. A design that has a gap
before it is rounded, as many of the published ones do, gets a mark (`GAP_MARK`), which the table explains.

The title of a figure of a simulation states what was simulated, whether that covers or not. It shows the
setting itself, to the precision of the stored results (`full_angle`).
"""

from dataclasses import dataclass, replace

from walkersim.certification.layouts import PolarStar
from walkersim.exact_coverage.exact_check import (
    Design,
    ExactVerdict,
    ZoneRequirement,
    check_exactly,
    find_gap,
)
from walkersim.synthesis.analytical import WalkerStarDesign

FEWEST_DECIMALS = 2
"""Fewer would often cover too, but give away margin: up to 0.05 degrees with one decimal, 0.5 with none."""
STORED_DECIMALS = 6
"""Decimals of an angle in the stored results."""
MARGIN_TOLERANCE_deg = 1e-4
"""How exactly the margin is recorded, as in the stored results."""
GAP_MARK = r"$^\dagger$"
"""LaTeX behind a design that leaves a gap."""


@dataclass(frozen=True)
class PrintedDesign:
    """A design with the inclination that is printed, and what is proven of exactly this design."""

    design: Design
    zone: ZoneRequirement
    num_decimals: int
    verdict: ExactVerdict

    @property
    def num_sats(self) -> int:
        """Number of satellites in the constellation."""
        return self.design.num_planes * self.design.sats_per_plane

    @property
    def walker_notation(self) -> str:
        """Satellites, planes and phasing, for example "56/4/2"."""
        return f"{self.num_sats}/{self.design.num_planes}/{self.design.phasing:g}"

    @property
    def inclination(self) -> str:
        """The inclination in degrees as it is printed."""
        return f"{self.design.inclination_deg:.{self.num_decimals}f}"

    @property
    def mark(self) -> str:
        """What a table prints behind the design: nothing if it covers."""
        return "" if self.verdict.is_covered else GAP_MARK

    @property
    def record(self) -> str:
        """All that is needed to check the design again, and its margin."""
        south, north = (full_angle(latitude_deg) for latitude_deg in self.zone.latitude_range_deg)
        planes = ""
        if isinstance(self.design, PolarStar):
            planes = f", planes {self.design.plane_spacing_deg:.4f} degrees apart"
        covers = "covers" if self.verdict.is_covered else "HAS A GAP"
        # For a design that covers, this is the proven bound, at most 0.0001 degrees below the lowest margin.
        margin_deg = (
            self.verdict.margin_lower_bound_deg if self.verdict.is_covered else self.verdict.lowest_margin_deg
        )
        return (
            f"{self.design.orbit_height_m / 1e3:g} km, latitudes {south} to {north}, {self.design.kind} "
            f"{self.walker_notation} at {self.inclination} degrees{planes}: {covers}, "
            f"margin {margin_deg:.4f} degrees"
        )


def as_printed(design: Design, zone: ZoneRequirement) -> PrintedDesign:
    """Return a design with its inclination rounded to the fewest decimals at which it is proven to cover.

    These are at least `FEWEST_DECIMALS`, unless the inclination is a whole number. A design with a gap is
    rounded to the fewest.
    """
    covers = find_gap(design, zone).is_covered
    fewest = 0 if float(design.inclination_deg).is_integer() else FEWEST_DECIMALS
    for num_decimals in range(fewest, STORED_DECIMALS + 1):
        rounded = replace(design, inclination_deg=round(design.inclination_deg, num_decimals))
        verdict = check_exactly(rounded, zone, MARGIN_TOLERANCE_deg)
        if verdict.is_covered or not covers:
            return PrintedDesign(rounded, zone, num_decimals, verdict)
    raise ValueError(f"{design} covers, but not with an inclination of {STORED_DECIMALS} decimals")


def gap_footnote(rows: str, num_columns: int) -> str:
    """Return the line under a table that explains `GAP_MARK`, or nothing if no row has it."""
    if GAP_MARK not in rows:
        return ""
    return rf"    \multicolumn{{{num_columns}}}{{l}}{{{GAP_MARK} Leaves a coverage gap}} \\" + "\n"


def star_to_check(star: WalkerStarDesign) -> PolarStar:
    """Return a Star of the street-of-coverage formula, with its plane spacing, for the exact check."""
    return PolarStar(
        "star",
        star.orbit_height_m,
        star.inclination_deg,
        star.num_planes,
        star.sats_per_plane,
        star.phasing,
        star.co_rotating_spacing_deg,
    )


def full_angle(angle_deg: float) -> str:
    """Return an angle as precisely as the results store it, for example "76.909091" or "90"."""
    return f"{angle_deg:.{STORED_DECIMALS}f}".rstrip("0").rstrip(".")


def latitude_text(latitude_deg: float) -> str:
    """Return a latitude without rounding it: in degrees and minutes if that is exact, else in degrees.

    The edge of the paper's region is 54°35'. Written as 54.6° it would be another region.
    """
    minutes = round(abs(latitude_deg) * 60)
    if abs(minutes - abs(latitude_deg) * 60) > 1e-6:
        return f"{full_angle(latitude_deg)}°"
    sign = "-" if latitude_deg < 0 else ""
    degrees, minutes = divmod(minutes, 60)
    return f"{sign}{degrees}°{minutes:02d}'" if minutes else f"{sign}{degrees}°"


def latitude_in_latex(latitude_deg: float) -> str:
    """Return `latitude_text` for a table."""
    return latitude_text(latitude_deg).replace("°", r"\textdegree{}").replace("'", "$'$")

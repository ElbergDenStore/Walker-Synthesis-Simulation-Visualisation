"""The designs that pass the search at one orbit height, and the one that tables and figures show."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class PassingDesign:
    """One constellation that covers the region."""

    num_planes: int
    sats_per_plane: int
    num_sats: int
    inclination_deg: float
    phasing: float


def representative_design(passing: Sequence[PassingDesign]) -> PassingDesign:
    """Return the design with the fewest planes, in the middle of its inclination band (decision D33).

    `passing` holds designs of equal size, in the order of the grid. By the criterion of the search they are
    equally good. Fewer planes mean fewer launches, so the rule is:

    1. Group the designs by architecture: planes, satellites per plane and phasing. The passing band of a
       group goes from its lowest to its highest inclination.
    2. Take the group with the fewest planes. Of several, take the one with the widest band, then the one with
       more passing designs, then the first in the grid.
    3. In that group, take the design nearest the middle of the band; of two equally near, the lower one.

    A design at the end of a band passes from some start times and fails from others; in the middle of a wide
    band the start time does not matter (docs/findings.md, 10l). The group with the fewest planes can have a
    narrow band, and then no design with such a margin. Rarely a design inside a band has failed; the rule
    does not look for such holes. MATLAB stores whichever design a worker finished first.
    """
    groups: dict[tuple[int, int, float], list[PassingDesign]] = {}
    for design in passing:
        architecture = (design.num_planes, design.sats_per_plane, design.phasing)
        groups.setdefault(architecture, []).append(design)

    # Rounded, so that equal widths and equal distances compare as equal.
    def preference(group: list[PassingDesign]) -> tuple[int, float, int]:
        lowest_deg, highest_deg = _band_deg(group)
        return (group[0].num_planes, -round(highest_deg - lowest_deg, 9), -len(group))

    preferred = min(groups.values(), key=preference)
    middle_deg = sum(_band_deg(preferred)) / 2
    return min(preferred, key=lambda design: round(abs(design.inclination_deg - middle_deg), 9))


def _band_deg(designs: Sequence[PassingDesign]) -> tuple[float, float]:
    """Return the lowest and the highest inclination."""
    inclinations_deg = [design.inclination_deg for design in designs]
    return min(inclinations_deg), max(inclinations_deg)

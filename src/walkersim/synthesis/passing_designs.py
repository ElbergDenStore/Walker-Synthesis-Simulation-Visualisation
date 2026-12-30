"""The designs that pass the search at one orbit height, and the one that tables and figures show."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class PassingDesign:
    """One constellation that covers the region."""

    index: int
    """Its place in the full grid of candidates. Neighbouring inclinations have consecutive numbers."""
    num_planes: int
    sats_per_plane: int
    num_sats: int
    inclination_deg: float
    phasing: float


SMALLEST_TOLERANT_BAND = 3
"""Designs in a band whose middle one has a passing neighbour on both sides."""


def representative_design(passing: Sequence[PassingDesign]) -> PassingDesign:
    """Return the design with the fewest planes that tolerates a small error in inclination (decision D33).

    `passing` holds designs of equal size, in the order of the grid. By the criterion of the search they are
    equally good. Fewer planes mean fewer launches, but no satellite flies at exactly the designed
    inclination, and a design at the edge of what covers the region may have a gap that the search missed. A
    design that passes at one inclination and fails at the next is therefore no design to show. The rule:

    1. A band is a run of neighbouring inclinations that all pass, for the same planes, satellites per plane
       and phasing.
    2. Take the bands of at least three designs. Their middle one still passes one step of the grid higher
       and one step lower. If there is no such band, take all bands.
    3. Of these, take the band with the fewest planes; of several, the widest; then the first in the grid.
    4. Show the design in its middle; of two, the lower one.
    """
    bands = inclination_bands(passing)
    tolerant_bands = [band for band in bands if len(band) >= SMALLEST_TOLERANT_BAND]
    preferred = min(tolerant_bands or bands, key=lambda band: (band[0].num_planes, -len(band)))
    return preferred[(len(preferred) - 1) // 2]


def inclination_bands(passing: Sequence[PassingDesign]) -> list[list[PassingDesign]]:
    """Return the runs of neighbouring inclinations of the same architecture, each from low to high."""
    bands: list[list[PassingDesign]] = []
    for design in passing:
        previous = bands[-1][-1] if bands else None
        if previous is not None and _are_neighbours(previous, design):
            bands[-1].append(design)
        else:
            bands.append([design])
    return bands


def _are_neighbours(first: PassingDesign, second: PassingDesign) -> bool:
    return second.index == first.index + 1 and (
        (first.num_planes, first.sats_per_plane, first.phasing)
        == (second.num_planes, second.sats_per_plane, second.phasing)
    )

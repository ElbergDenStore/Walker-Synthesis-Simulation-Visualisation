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
    margin_deg: float | None = None
    """Proven margin: no place has a smaller one at any time (`Evaluation.margin_deg`). None if the design was
    accepted because no sampled user met a gap."""
    seam_ratio: float | None = None
    """Of a Star whose configuration gives values for it, `SynthesisConfig.seam_ratio`."""


SMALLEST_TOLERANT_BAND = 3
"""Designs in a band whose middle one has a passing neighbour on both sides."""


def representative_design(passing: Sequence[PassingDesign]) -> PassingDesign:
    """Return the design to show, of designs of equal size that all pass the search, in the order of the grid.

    Where margins are proven, it is the design with the largest one (decision D42): the margin is what the
    errors of a real orbit use up. In a sampled search it is `design_in_tolerant_band`.
    """
    if all(design.margin_deg is not None for design in passing):
        return max(passing, key=lambda design: design.margin_deg)
    return design_in_tolerant_band(passing)


def design_in_tolerant_band(passing: Sequence[PassingDesign]) -> PassingDesign:
    """Return the design with the fewest planes that tolerates a small error in inclination (decision D33).

    By the criterion of a sampled search all of `passing` are equally good. Fewer planes mean fewer launches,
    but no satellite flies at exactly the designed inclination, and a design at the edge of what covers the
    region may have a gap that the search missed. A design that passes at one inclination and fails at the
    next is therefore no design to show.

    So the design comes from the middle of a band: a run of neighbouring inclinations that all pass, for the
    same planes, satellites per plane and phasing. In a band of three or more, the middle one still passes one
    step of the grid higher and one step lower, and only if there is no such band do shorter ones count. Among
    the bands that count, the one with the fewest planes is taken; of several, the widest; then the first in
    the grid. If two designs share the middle of the band, the first one is shown.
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

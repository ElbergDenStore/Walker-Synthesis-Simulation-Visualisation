"""The roundest ellipse on which the fewest satellites still serve a region.

The search for the fewest satellites shows the design that keeps them highest in the sky, and that is often a
very long ellipse: far away at the apogee, and through the radiation belts and close to the air at the
perigee. This asks how round the ellipse may be with the same number of satellites. The roundest one has the
nearest apogee and the highest perigee, and just fulfils the requirement.

"Roundest" is the smallest eccentricity found. That a rounder one never serves is mostly proven on the way,
but where a layout stays open it only was not found.
"""

import numpy as np

from walkersim.exact_coverage.ellipse_pattern import layouts_of
from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional_ellipses.best_design import EllipseDesign
from walkersim.synthesis.regional_ellipses.fewest import decide
from walkersim.synthesis.regional_ellipses.orbit_kinds import OrbitKind

STEP = 0.01
"""To within which the eccentricity is found."""
MOST_BOXES = 4_000
"""Of one layout. An eccentricity that is too close to call within these is tried out, and may count as too
small."""


def gentlest_design(
    kind: OrbitKind, region: Region, num_sats: int, known_eccentricity: float
) -> EllipseDesign | None:
    """Return a design of `num_sats` satellites that serves the region, at most `STEP` more eccentric than the
    smallest eccentricity that lets so many serve it. None if the known one is that already."""
    never, serves, best = 0.0, known_eccentricity, None
    while serves - never > STEP:
        middle = (never + serves) / 2
        rounder = _design_up_to(kind, region, num_sats, middle)
        if rounder is None:
            never = middle
        else:
            best, serves = rounder, rounder.ellipse.eccentricity
    return best


def _design_up_to(
    kind: OrbitKind, region: Region, num_sats: int, highest_eccentricity: float
) -> EllipseDesign | None:
    """Return a design that serves with an eccentricity up to this one, or None if none was found."""
    for layout in layouts_of(num_sats):
        tables = [limits.copy() for limits in kind.limits(layout)]
        for limits in tables:
            limits[0] = np.minimum(limits[0], highest_eccentricity)
        design = decide(kind, layout, region, tables, MOST_BOXES).design
        if design is not None:
            return design
    return None

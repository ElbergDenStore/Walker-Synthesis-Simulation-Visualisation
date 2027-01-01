"""Better angles for a regional Walker design that is known to cover.

The search ends at the first inclination and offset that cover, which are mostly near the edge of what covers.
Here both are moved to where the lowest margin is larger. That no better ones exist is not proven. The
margin is.
"""

import math
from dataclasses import replace

import numpy as np
from scipy.optimize import minimize

from walkersim.exact_coverage.region_check import Region
from walkersim.synthesis.regional.designs import RegionalWalker

MOST_STEPS = 80
FIRST_STEP_deg = 0.05
"""For the inclination and the offset."""
TOLERANCE_deg = 1e-4
DECIMALS = 3


def proven_margin_deg(design: RegionalWalker, region: Region) -> float:
    """Return by what angle every footprint could shrink, seen from the Earth's centre. Negative for a design
    that is not proven to cover."""
    return math.degrees(design.worst_point(region, TOLERANCE_deg).lower_bound)


def with_larger_margin(design: RegionalWalker, region: Region) -> RegionalWalker:
    """Return the design with the inclination and the offset of the largest margin met near by, or as it
    is."""
    first = np.array([design.inclination_deg, design.first_node_deg])

    def at(angles_deg: np.ndarray) -> RegionalWalker:
        inclination_deg, first_node_deg = np.round(angles_deg, DECIMALS).tolist()
        return replace(design, inclination_deg=inclination_deg, first_node_deg=first_node_deg)

    steps = np.array([[0, 0], [FIRST_STEP_deg, 0], [0, FIRST_STEP_deg]])
    best = minimize(
        lambda angles_deg: -math.degrees(at(angles_deg).worst_point(region).margin),
        first,
        method="Nelder-Mead",
        options={"initial_simplex": first + steps, "maxfev": MOST_STEPS, "xatol": 1e-3, "fatol": 1e-4},
    )
    found = at(best.x)
    return found if proven_margin_deg(found, region) > proven_margin_deg(design, region) else design

"""For which orbits the smallest number of satellites is proven, what real ones cost, and what to do about it.

A design is proven for perfect circles. Its margin may be less than what real orbits take, and then it is no
constellation to build. So the page says both directly beside the word "proven".
"""

import math

from walkersim.angle_text import full_angle
from walkersim.config import SmallestSearchConfig, SynthesisConfig
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.plotting.plain_words import TERMS
from walkersim.plotting.stated_search import StatedDesign
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.lower_orbits import NOT_A_LIMIT, LOWER_BY_m, margin_lost_deg

IDEAL_ORBITS_ONLY = (
    f"This holds for perfectly circular {TERMS.orbit}s of equal height, with every satellite working."
)
"""What goes with every "proven" on a page. The page of a finished search says more: `what_it_holds_for`."""


def what_it_holds_for(
    design: FoundDesign | StatedDesign, config: SmallestSearchConfig | SynthesisConfig, has_room: bool
) -> str:
    """Return for which orbits it is proven that a design covers, and what real ones cost
    (`synthesis/smallest/lower_orbits.py`). `has_room` is what the result says of its margin."""
    lost_deg = margin_lost_deg(design.orbit_height_km * 1e3, config.min_elevation_deg)
    spare = f"about {_on_the_ground(design.margin_deg)} to spare"
    if not has_room:
        spare = f"only {spare}, so they would then leave gaps"
    return (
        f"{IDEAL_ORBITS_ONLY} "
        f"Real {TERMS.orbit}s rise and fall by some kilometres. If all satellites flew {LOWER_BY_m / 1e3:g} "
        f"km lower, the radius of each {TERMS.footprint} would be about {_on_the_ground(lost_deg)} smaller. "
        f"These satellites have {spare}. {NOT_A_LIMIT}"
    )


def _on_the_ground(angle_deg: float) -> str:
    """Return an angle at the Earth's centre as a distance on the ground, rounded down."""
    distance_km = math.radians(angle_deg) * EARTH_RADIUS_EQUATOR_m / 1e3
    if distance_km >= 10:
        return f"{math.floor(distance_km)} km"
    return f"{math.floor(distance_km * 10) / 10:g} km"


def ask_instead(config: SmallestSearchConfig | SynthesisConfig, elevation_with_room_deg: float) -> str:
    """Return what to do about a design that has no room for real orbits."""
    return (
        f"Ask for {full_angle(elevation_with_room_deg)}° instead, and the answer still keeps "
        f"{full_angle(config.min_elevation_deg)}° if they fly that much lower."
    )

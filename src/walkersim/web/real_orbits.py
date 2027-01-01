"""For which orbits it is proven that a design is enough, what real ones cost, and what to do about it.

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
from walkersim.synthesis.smallest.lower_orbits import (
    NOT_A_LIMIT,
    LOWER_BY_m,
    margin_lost_deg,
    rounded_loss,
    rounded_spare,
)

IDEAL_ORBITS_ONLY = (
    f"This holds for perfectly circular {TERMS.orbit}s of equal height, with every satellite working."
)
"""What goes with every "proven" on a page. The page of a finished search says more: `what_it_holds_for`."""
NO_ROOM = "*"
"""In a table, the mark of a design that has no room for real orbits."""
ABOUT_NO_ROOM = (
    f"{NO_ROOM} No room for {TERMS.real_orbit}s, which rise and fall by some kilometres: if all satellites "
    f"flew {LOWER_BY_m / 1e3:g} km lower, this {TERMS.constellation} would leave gaps."
)
"""What stands below such a table."""


def what_it_holds_for(
    design: FoundDesign | StatedDesign, config: SmallestSearchConfig | SynthesisConfig, has_room: bool
) -> str:
    """Return for which orbits it is proven that a design covers, and what real ones cost
    (`synthesis/smallest/lower_orbits.py`). `has_room` is what the result says of its margin.

    The loss is rounded up and the margin down, each to the 0.1 km below 10 km and to the kilometre above."""
    lost_deg = margin_lost_deg(design.orbit_height_km * 1e3, config.min_elevation_deg)
    lost_km, spare_km = _on_the_ground_km(lost_deg), _on_the_ground_km(design.margin_deg)
    lost_km = rounded_loss(lost_km, _num_decimals(lost_km))
    spare_km = rounded_spare(spare_km, _num_decimals(spare_km))
    if has_room:
        # Where the two are nearly equal, the numbers as rounded would say that there is too little.
        spare = "just enough to spare" if spare_km < lost_km else f"about {spare_km:g} km to spare"
    else:
        spare = f"only about {spare_km:g} km to spare" if spare_km > 0 else "less than 0.1 km to spare"
        spare += ", so they would then leave gaps"
    return (
        f"{IDEAL_ORBITS_ONLY} "
        f"{TERMS.real_orbit.capitalize()}s rise and fall by some kilometres. If all satellites flew "
        f"{LOWER_BY_m / 1e3:g} km lower, the radius of each {TERMS.footprint} would be about {lost_km:g} km "
        f"smaller. These satellites have {spare}. {NOT_A_LIMIT}"
    )


def spare_in_words(margin_deg: float) -> str:
    """Return a margin as a distance on the ground, rounded down: "about 23 km" or "less than 0.1 km"."""
    spare_km = _on_the_ground_km(margin_deg)
    spare_km = rounded_spare(spare_km, _num_decimals(spare_km))
    return f"about {spare_km:g} km" if spare_km > 0 else "less than 0.1 km"


def _on_the_ground_km(angle_deg: float) -> float:
    """Return an angle at the Earth's centre as a distance on the ground."""
    return math.radians(angle_deg) * EARTH_RADIUS_EQUATOR_m / 1e3


def _num_decimals(distance_km: float) -> int:
    return 0 if distance_km >= 10 else 1


def ask_instead(config: SmallestSearchConfig | SynthesisConfig, elevation_with_room_deg: float) -> str:
    """Return what to do about a design that has no room for real orbits."""
    return (
        f"Ask for {full_angle(elevation_with_room_deg)}° instead, and the answer still keeps "
        f"{full_angle(config.min_elevation_deg)}° if they fly that much lower."
    )

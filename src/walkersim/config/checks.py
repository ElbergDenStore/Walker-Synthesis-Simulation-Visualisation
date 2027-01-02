"""Range checks shared by the configuration classes. Messages name the class, the field and its value."""

import math
from collections.abc import Sequence
from datetime import timedelta
from typing import Any, Literal, get_args, get_origin, get_type_hints

from walkersim import _core
from walkersim.angle_text import full_angle, latitude_text
from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg
from walkersim.geometry.satellite_view import highest_served_latitude_deg

HIGHEST_ELEVATION_OF_SWEEP_deg = 89.8


def check(config: Any, field: str, is_valid: bool, expected: str) -> None:
    """Raise ValueError, saying what was `expected` of `config.<field>`, unless `is_valid`."""
    if not is_valid:
        value = getattr(config, field)
        raise ValueError(f"{type(config).__name__}.{field} is {value!r}, expected {expected}")


def check_positive(config: Any, *fields: str) -> None:
    """Raise ValueError if one of `fields` is zero or negative."""
    for field in fields:
        check(config, field, getattr(config, field) > 0, "a value above 0")


def check_min_satellites_in_view(config: Any) -> None:
    """Raise ValueError unless `min_satellites_in_view` is a number of satellites that can be checked."""
    number = config.min_satellites_in_view
    is_valid = type(number) is int and 1 <= number <= _core.LARGEST_RANK
    expected = f"a whole number from 1 to {_core.LARGEST_RANK}"
    check(config, "min_satellites_in_view", is_valid, expected)


def check_choices(config: Any) -> None:
    """Raise ValueError if a field declared as `Literal[...]` holds none of its choices."""
    for field, field_type in get_type_hints(type(config)).items():
        if get_origin(field_type) is Literal:
            choices = get_args(field_type)
            check(config, field, getattr(config, field) in choices, f"one of {', '.join(map(repr, choices))}")


def check_region(config: Any) -> None:
    """Raise ValueError unless elevation limit and latitude range are possible angles."""
    check(config, "min_elevation_deg", 0 <= config.min_elevation_deg < 90, "an angle from 0 to below 90")
    check_latitudes(config)


def check_gaps_stay_at_lower_heights(config: Any, orbit_heights_km: Sequence[float]) -> None:
    """Raise ValueError if a search over several orbit heights asks for an elevation too near the zenith.

    Such a search does not try again at a lower height what has a gap at a greater one. That is proven for
    elevations up to `HIGHEST_ELEVATION_OF_SWEEP_deg`: seen from the ellipsoid, a satellite this near the
    zenith can stand higher when its orbit is lower (docs/certificate.md, "The exact check"). Of the heights,
    the first and the last are enough.
    """
    is_proven = config.min_elevation_deg <= HIGHEST_ELEVATION_OF_SWEEP_deg
    expected = (
        f"at most {HIGHEST_ELEVATION_OF_SWEEP_deg} for a search over several orbit heights, which relies on "
        "lower satellites standing lower. One orbit height at a time has no such limit"
    )
    check(config, "min_elevation_deg", is_proven or len(set(orbit_heights_km)) == 1, expected)


def check_latitudes(config: Any) -> None:
    """Raise ValueError unless `latitude_range_deg` runs from south to north."""
    south, north = config.latitude_range_deg
    check(config, "latitude_range_deg", -90 <= south <= north <= 90, "[south, north] within -90 to 90")


def check_longitudes(config: Any) -> None:
    """Raise ValueError unless `longitude_range_deg` runs from west to east."""
    west, east = config.longitude_range_deg
    check(config, "longitude_range_deg", -180 <= west <= east <= 180, "[west, east] within -180 to 180")


def check_utc(config: Any, field: str) -> None:
    """Raise ValueError unless the date and time in `field` is marked as UTC."""
    is_utc = getattr(config, field).utcoffset() == timedelta(0)
    check(config, field, is_utc, "a UTC time such as 2025-06-01T12:00:00Z")


def check_inclination_is_in_degrees(config: Any, inclination_deg: float, orbit_height_m: float) -> None:
    """Raise ValueError if an inclination was probably given in radians.

    That is so if it is at most pi and the region of `config` never sees a satellite. Nearer the equator an
    orbit with so low an inclination makes sense, and is accepted.
    """
    reach_deg = highest_served_latitude_deg(orbit_height_m, inclination_deg, config.min_elevation_deg)
    nearest_deg = latitude_nearest_equator_deg(config.latitude_range_deg)
    if 0 < inclination_deg <= math.pi and reach_deg < nearest_deg:
        inclination = full_angle(inclination_deg)
        raise ValueError(
            f"inclination_deg = {inclination} is {inclination} degrees. Such an orbit serves "
            f"latitudes up to {reach_deg:.0f} degrees, and the region starts at "
            f"{latitude_text(nearest_deg)}. "
            f"Did you mean {inclination} radians, which is {math.degrees(inclination_deg):.4g}?"
        )


def check_links_are_below_orbit(backhaul: Any, orbit_height_m: float) -> None:
    """Raise ValueError if inter-satellite links must pass above the orbit, so that none can exist."""
    links = backhaul and backhaul.inter_satellite_links
    if links and links.min_grazing_altitude_m >= orbit_height_m:
        raise ValueError(
            f"min_grazing_altitude_m = {links.min_grazing_altitude_m:_.15g} is "
            f"{links.min_grazing_altitude_m / 1e3:g} km, which is not below the orbit at "
            f"{orbit_height_m / 1e3:g} km. No link between satellites could exist"
        )

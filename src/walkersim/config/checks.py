"""Range checks shared by the configuration classes. Messages name the class, the field and its value."""

from datetime import timedelta
from typing import Any, Literal, get_args, get_origin, get_type_hints


def check(config: Any, field: str, is_valid: bool, expected: str) -> None:
    """Raise ValueError, saying what was `expected` of `config.<field>`, unless `is_valid`."""
    if not is_valid:
        value = getattr(config, field)
        raise ValueError(f"{type(config).__name__}.{field} is {value!r}, expected {expected}")


def check_positive(config: Any, *fields: str) -> None:
    """Raise ValueError if one of `fields` is zero or negative."""
    for field in fields:
        check(config, field, getattr(config, field) > 0, "a value above 0")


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

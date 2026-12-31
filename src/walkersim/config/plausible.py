"""Plausible ranges of physical settings, each written beside the field it belongs to.

    frequency_Hz: Annotated[float, Between("30 MHz", "300 GHz")]

A number in the wrong unit is the usual mistake in a configuration. The simulation would run with it and give
results that look normal. `check_ranges` refuses such a number, and says how it was read and what was probably
meant. A range is there to catch wrong units and signs, so it is wide: whatever a study could want is inside.
"""

from dataclasses import dataclass
from typing import Annotated, Any, get_args, get_origin, get_type_hints

import numpy as np

UNIT_FAMILIES = (
    {"m": 1.0, "km": 1e3},
    {"Hz": 1.0, "kHz": 1e3, "MHz": 1e6, "GHz": 1e9},
    {"ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0, "days": 86_400.0},
    {"degrees": 1.0},
    {"dB": 1.0},
    {"dBi": 1.0},
    {"dBW/m²/MHz": 1.0},
)
"""Units of the same quantity, smallest first, each with its size."""

UNIT_OF_ENDING = {
    "_dBW_m2_MHz": "dBW/m²/MHz",
    "_dBi": "dBi",
    "_dB": "dB",
    "_deg": "degrees",
    "_Hz": "Hz",
    "_km": "km",
    "_m": "m",
    "_s": "s",
}
"""The unit of a field is the ending of its name."""


@dataclass(frozen=True)
class Between:
    """A plausible range, both ends included, written with units: `Between("100 km", "50 000 km")`."""

    lowest: str
    highest: str
    or_zero: bool = False
    """Whether 0 is allowed as well."""

    def mistake(self, value: float, unit: str) -> str | None:
        """Return what is wrong with `value`, a number of `unit`, or None if it is plausible.

        For example "is 1 km, expected 100 km to 50 000 km. Did you mean 1 000 km, which is 1_000_000?"
        """
        if self._contains(value, unit):
            return None
        zero = "0, or " if self.or_zero else ""
        text = f"is {_readable(value, unit)}, expected {zero}{self.lowest} to {self.highest}"
        meant = [f"{_spaced(value)} {other}" for other in _family_of(unit) if self._contains(value, other)]
        if value > 0 and self._contains(-value, unit):
            meant.append(f"{_spaced(-value)} {unit}")
        if meant:
            options = " or ".join(f"{guess}, which is {_in_unit(guess, unit):_.15g}" for guess in meant)
            text += f". Did you mean {options}?"
        return text

    def _contains(self, value: float, unit: str) -> bool:
        if self.or_zero and value == 0:
            return True
        return _in_unit(self.lowest, unit) <= value <= _in_unit(self.highest, unit)


ORBIT_HEIGHT = Between("100 km", "50 000 km")
"""Below 100 km the atmosphere ends an orbit within a day. The geostationary orbit is at 35 786 km."""


def check_ranges(config: Any) -> None:
    """Raise ValueError if a field declared as `Annotated[..., Between(...)]` holds an implausible number.

    A field that is None is left out. If a field holds several numbers, each one is checked. Of evenly spaced
    values, all lie between the first and the last, so those two are enough: a range of any length is checked
    without being made.
    """
    for field, field_type in get_type_hints(type(config), include_extras=True).items():
        value = getattr(config, field)
        if get_origin(field_type) is not Annotated or value is None:
            continue
        plausible = next(note for note in get_args(field_type) if isinstance(note, Between))
        is_range = hasattr(value, "values")  # `EvenlySpaced`
        numbers = (value.first, value.last) if is_range else value
        for number in np.atleast_1d(numbers).tolist():
            mistake = plausible.mistake(number, _unit_of(field))
            if mistake is not None:
                raise ValueError(f"{type(config).__name__}.{field} = {number:_.15g} {mistake}")


def _unit_of(field: str) -> str:
    return next(unit for ending, unit in UNIT_OF_ENDING.items() if field.endswith(ending))


def _family_of(unit: str) -> dict[str, float]:
    return next(family for family in UNIT_FAMILIES if unit in family)


def _in_unit(quantity: str, unit: str) -> float:
    """Return a quantity such as "50 000 km" as a number of `unit`."""
    number, _, own_unit = quantity.rpartition(" ")
    sizes = _family_of(unit)
    return float(number.replace(" ", "")) * sizes[own_unit] / sizes[unit]


def _readable(value: float, unit: str) -> str:
    """Return the value in the largest unit in which it is at least 1, for example "12 GHz"."""
    sizes = _family_of(unit)
    size = abs(value) * sizes[unit]
    best = max((other for other in sizes if sizes[other] <= size), key=sizes.get, default=unit)
    return f"{_spaced(value * sizes[unit] / sizes[best])} {best}"


def _spaced(value: float) -> str:
    """Return a number with spaces between the thousands."""
    return f"{value:,.10g}".replace(",", " ")

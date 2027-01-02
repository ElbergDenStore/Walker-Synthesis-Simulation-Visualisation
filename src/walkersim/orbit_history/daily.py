"""All satellites at the same moments: midnight UTC of every day.

Element sets hold at odd times, a different one for each satellite. Angles that grow by 360 degrees in 95
minutes can only be compared at the same moment, so each satellite is carried to midnight from the set before
it and from the set after it, with the rates of those sets, and the two results are averaged. The set that is
nearer in time counts more.
"""

from dataclasses import dataclass, fields

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets

LONGEST_GAP_DAYS = 5.5
"""Between two sets that are further apart nothing is said about a satellite. The series misses up to three
days in a row, which leaves up to five days between the sets of some satellites."""


@dataclass(frozen=True)
class DailyElements:
    """The orbits of many satellites at midnight UTC of many days.

    `day` is `[day]` in days since 1970-01-01, `satellite` is `[satellite]`, and the others are `[day,
    satellite]`, NaN where the orbit is not known.
    """

    day: np.ndarray
    satellite: np.ndarray
    orbit_height_m: np.ndarray
    inclination_deg: np.ndarray
    node_deg: np.ndarray
    argument_of_latitude_deg: np.ndarray

    def of_satellites(self, which: np.ndarray) -> "DailyElements":
        """Return some of the satellites, given as a mask or as indices."""
        per_satellite = {
            field.name: getattr(self, field.name)[:, which]
            for field in fields(self)
            if field.name not in ("day", "satellite")
        }
        return DailyElements(self.day, self.satellite[which], **per_satellite)

    def of_days(self, which: np.ndarray | slice) -> "DailyElements":
        """Return some of the days, given as a mask or a slice."""
        per_day = {
            field.name: getattr(self, field.name)[which]
            for field in fields(self)
            if field.name != "satellite"
        }
        return DailyElements(satellite=self.satellite, **per_day)


def daily_elements(sets: ElementSets, days: np.ndarray) -> DailyElements:
    """Return the orbits of all satellites at midnight of `days`. `sets` must be `in_order`."""
    satellites, first_set = np.unique(sets.satellite, return_index=True)
    result = np.full((4, len(days), len(satellites)), np.nan)
    last_set = np.append(first_set[1:], len(sets))
    for index, (start, end) in enumerate(zip(first_set, last_set, strict=True)):
        if end - start > 1:
            result[:, :, index] = _at_midnights(sets.select(np.arange(start, end)), days)
    return DailyElements(np.asarray(days), satellites, *result)


def latest_elements(sets: ElementSets, day: float) -> DailyElements:
    """Return the orbit of every satellite at one moment, carried there from its latest set alone.

    Sets more than `LONGEST_GAP_DAYS` away are not used. For a file with today's orbits. `sets` must be
    `in_order`.
    """
    near = sets.select(np.abs(sets.day - day) <= LONGEST_GAP_DAYS)
    last_of_satellite = np.append(np.diff(near.satellite) != 0, True)
    near = near.select(last_of_satellite)
    node_deg, argument_deg = _carried_to(near, np.arange(len(near)), np.full(len(near), day))
    return DailyElements(
        np.array([day]),
        near.satellite,
        near.orbit_height_m()[None],
        near.inclination_deg[None],
        node_deg[None] % 360,
        argument_deg[None] % 360,
    )


def _at_midnights(sets: ElementSets, days: np.ndarray) -> np.ndarray:
    """Return height, inclination, node and argument of latitude of one satellite, `[quantity, day]`."""
    after = np.searchsorted(sets.day, days).clip(1, len(sets) - 1)
    before = after - 1
    gap_days = sets.day[after] - sets.day[before]
    share_of_after = (days - sets.day[before]) / gap_days
    is_known = (share_of_after >= 0) & (share_of_after <= 1) & (gap_days <= LONGEST_GAP_DAYS)

    height_m = sets.orbit_height_m()
    mixed = [
        quantity[before] + share_of_after * (quantity[after] - quantity[before])
        for quantity in (height_m, sets.inclination_deg)
    ]
    from_before, from_after = _carried_to(sets, before, days), _carried_to(sets, after, days)
    for angle_before, angle_after in zip(from_before, from_after, strict=True):
        difference = wrapped_deg(angle_after - angle_before)
        mixed.append((angle_before + share_of_after * difference) % 360)
    return np.where(is_known, np.array(mixed), np.nan)


def _carried_to(sets: ElementSets, which: np.ndarray, days: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return node and argument of latitude at `days`, each from the set `which` and its own rates."""
    elapsed_days = days - sets.day[which]
    node_deg = sets.node_deg[which] + sets.node_rate_deg_per_day()[which] * elapsed_days
    argument_deg = (
        sets.argument_of_latitude_deg()[which] + sets.argument_rate_deg_per_day()[which] * elapsed_days
    )
    return node_deg, argument_deg


def wrapped_deg(angle_deg: np.ndarray) -> np.ndarray:
    """Return the same angle between -180 and 180 degrees."""
    return (np.asarray(angle_deg) + 180) % 360 - 180

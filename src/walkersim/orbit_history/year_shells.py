"""The shells of a year: which satellites are on station, and how the shells' planes and places moved.

`StationedShell` is a shell with everything that does not count left out: an orbit is NaN on each day on which
the satellite is not on station. The tables of `year_tables.py` are calculated from these.
"""

from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np

from walkersim.orbit_history.daily import DailyElements
from walkersim.orbit_history.ground_tracks import MeasuredRates, measured_rates
from walkersim.orbit_history.in_step import (
    common_motion_deg,
    moved_since_deg,
    percentiles_by_day,
    places_deg,
)
from walkersim.orbit_history.shells import Shell, find_shells, on_station, planes_from_nodes

SHARE_OF_DAYS = 0.9
"""A satellite that was on station on so many of the days is one that stayed."""


@dataclass(frozen=True)
class StationedShell:
    """One shell of a constellation through the year."""

    constellation: str
    shell: Shell
    daily: DailyElements
    """NaN wherever a satellite is not on station; satellites that never were are left out."""
    first_day: int
    """Index of the day from which movements are counted."""

    @property
    def name(self) -> str:
        return f"{self.constellation} {self.shell.name}"

    @cached_property
    def num_on_station(self) -> np.ndarray:
        """`[day]`"""
        return np.isfinite(self.daily.orbit_height_m).sum(axis=1)

    @cached_property
    def num_that_stayed(self) -> int:
        return int((np.isfinite(self.daily.orbit_height_m).mean(axis=0) >= SHARE_OF_DAYS).sum())

    @cached_property
    def rates(self) -> MeasuredRates:
        return measured_rates(self.daily)

    @cached_property
    def places_deg(self) -> np.ndarray:
        """Places along the orbit, `[day, satellite]`."""
        return places_deg(self.daily.argument_of_latitude_deg)

    @cached_property
    def places_of_nodes_deg(self) -> np.ndarray:
        """Places around the equator, `[day, satellite]`."""
        return places_deg(self.daily.node_deg)

    @cached_property
    def plane(self) -> np.ndarray:
        """The plane of each satellite on the first day, `[satellite]`."""
        return planes_from_nodes(self.daily.node_deg[self.first_day])

    def moved_along_orbit_deg(self) -> np.ndarray:
        """Return how far each satellite is from where it was in the pattern on the first day."""
        return moved_since_deg(self.places_deg, self.first_day)

    def planes_moved_deg(self) -> np.ndarray:
        """Return how far each plane is from where it was among the others on the first day, `[day, plane]`.

        A plane moves as the middle one of its satellites does. Each of them is compared with its own node on
        the first day, so that nothing changes when some of them leave.
        """
        moved = moved_since_deg(self.places_of_nodes_deg, self.first_day)
        of_planes = [
            percentiles_by_day(moved[:, self.plane == number], (50,))
            for number in range(self.plane.max() + 1)
        ]
        return moved_since_deg(np.hstack(of_planes), self.first_day)

    def planes_turned_deg(self) -> np.ndarray:
        """Return how far all planes together have turned since the first day, `[day]`. East is positive."""
        turned = common_motion_deg(self.daily.node_deg)
        return turned - turned[self.first_day]

    def plane_distance_change_deg(self) -> np.ndarray:
        """Return how much the distance from each plane to the next has changed, `[day, plane]`."""
        moved = self.planes_moved_deg()
        return np.roll(moved, -1, axis=1) - moved


def stationed_shells(
    constellation: str, daily: DailyElements, first_day: int, least_sats: int
) -> list[StationedShell]:
    """Return the shells of the first day in which at least `least_sats` satellites stayed all year, the
    largest first."""
    shells = find_shells(daily.orbit_height_m[first_day], daily.inclination_deg[first_day], least_sats)
    result = []
    for shell in shells:
        station = on_station(daily, shell)
        ever = station.any(axis=0)
        kept = _without(daily.of_satellites(ever), ~station[:, ever])
        stationed = StationedShell(constellation, shell, kept, first_day)
        if stationed.num_that_stayed >= least_sats:
            result.append(stationed)
    return result


def _without(daily: DailyElements, is_left_out: np.ndarray) -> DailyElements:
    """Return the same with NaN for the days and satellites that do not count."""
    return replace(
        daily,
        **{
            name: np.where(is_left_out, np.nan, getattr(daily, name))
            for name in ("orbit_height_m", "inclination_deg", "node_deg", "argument_of_latitude_deg")
        },
    )


@dataclass(frozen=True)
class Drift:
    """How one shell moved against another."""

    planes_moved_deg: np.ndarray
    """How far the planes of the second have turned eastward, seen from the first, since the first day,
    `[day]`."""
    planes_deg_per_day: float
    slip_deg_per_day: float
    """How far its satellites run ahead along the orbit each day."""


def drift_between(first: StationedShell, second: StationedShell) -> Drift:
    """Measure how the planes and the satellites of two shells moved against each other."""
    moved = second.planes_turned_deg() - first.planes_turned_deg()
    days = np.arange(len(moved))
    return Drift(
        moved,
        float(np.polyfit(days, moved, 1)[0]),
        second.rates.turning_deg_per_day - first.rates.turning_deg_per_day,
    )


def offset_of_planes_deg(first: StationedShell, second: StationedShell, day: int) -> float:
    """Return how far east of a plane of the first shell the nearest planes of the second are, on one day.

    Only for two shells with the same number of evenly spread planes: then it is one number, between 0 and the
    distance between planes. NaN for others.
    """
    num_planes = first.plane.max() + 1
    if second.plane.max() + 1 != num_planes:
        return float("nan")
    # Taken times the number of planes, the nodes of evenly spread planes all point the same way.
    direction = [
        np.nanmean(np.exp(1j * np.radians(num_planes * shell.daily.node_deg[day])))
        for shell in (first, second)
    ]
    return float(np.degrees(np.angle(direction[1] / direction[0])) % 360 / num_planes)

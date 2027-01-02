"""The systems whose service is calculated, and which satellites of today belong to them.

They are those that the other tables show: `held_systems.csv` in the year, and `ellipses_today.csv` for those
launched since. They are named here so that their satellites of today can be put together. A satellite belongs
if the catalogue calls it operational, its owner and name are those of the system, and its turns per day are
those of the cycle today.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import SIDEREAL_RATE_deg_per_day
from walkersim.orbit_history.held_tables import system_name
from walkersim.orbit_history.payloads import Payload

TURNS_TOLERANCE = 1e-3
"""Share by which the turns per day may differ from the cycle's. At twice a day that is a drift of a third of
a degree a day; satellites that have been given up drift faster."""


@dataclass(frozen=True)
class System:
    """Satellites that work together: whose, called what, and after how many turns and days they return."""

    title: str
    owners: tuple[str, ...]
    names: tuple[str, ...]
    """As `system_name` gives them."""
    cycles: tuple[tuple[float, int], ...]
    """Turns and days; with several, the time to look at is that of the longest."""
    num_needed: int = 1
    statuses: str = "+"
    """The catalogue's codes of the satellites that count."""
    is_drawn: bool = True
    """Whether its map and its tracks are stored. One map without features stands for all global systems."""

    @property
    def days(self) -> int:
        """Return how long the pattern of all satellites over the Earth takes to come back."""
        return max(days for _, days in self.cycles)


BEIDOU = (("PRC",), ("BEIDOU",))
SYSTEMS = (
    System("Michibiki", ("JPN",), ("QZS",), ((1, 1),)),
    System("Michibiki, four at once", ("JPN",), ("QZS",), ((1, 1),), num_needed=4, is_drawn=False),
    System("NavIC, four at once", ("IND",), ("IRNSS", "NVS"), ((1, 1),), num_needed=4),
    System("BeiDou, 24 hours only, four at once", *BEIDOU, ((1, 1),), num_needed=4),
    System("BeiDou, medium only, four at once", *BEIDOU, ((13, 7),), num_needed=4, is_drawn=False),
    System("BeiDou, all, four at once", *BEIDOU, ((1, 1), (13, 7)), num_needed=4),
    System("GPS, four at once", ("US",), ("NAVSTAR",), ((2, 1),), num_needed=4, is_drawn=False),
    System("GLONASS, four at once", ("CIS",), ("GLONASS",), ((17, 8),), num_needed=4),
    System("Galileo, four at once", ("ESA",), ("GSAT",), ((17, 10),), num_needed=4, is_drawn=False),
    System("ASBM", ("NOR",), ("ASBM",), ((3, 2),)),
    System("Arktika-M", ("CIS",), ("ARKTIKA-M",), ((2, 1),)),
    System("Meridian", ("CIS",), ("MERIDIAN", "MERIDIAN-M"), ((2, 1),), statuses="+P"),
    System("EKS", ("CIS",), ("EKS",), ((2, 1),)),
    System("Shiyan-10 and TJS", ("PRC",), ("SHIYAN", "TJS"), ((2, 1),)),
    # Over the equator there is only one track, so this is no cycle but the rate that all of them share.
    System("O3b", ("O3B",), ("O",), ((4.9828, 1),), statuses="+P"),
)
SINGLES = (
    "LUDI TANCE-4 01A",
    "SDO",
    "SHIYAN-9 (SY-9)",
    "SHIYAN-29",
    "AMC-14",
    "GSAT0201 (GALILEO 5)",
    "GSAT0202 (GALILEO 6)",
    "ZHIHUI TIANWANG-1 01A",
    "ZHIHUI TIANWANG-1 01B",
    "YAOGAN-45",
    "YAOGAN-46",
    "XMM-NEWTON",
    "TELEOS-2",
    "KORSAT-1",
    "KORSAT-2",
    "KORSAT-3",
    "KORSAT-4",
)
"""Satellites that the document names beside the systems."""


def turns_per_day(sets: ElementSets) -> np.ndarray:
    """Return the turns of each satellite while the Earth turns once under its plane, from one element set
    each and the rates of J2."""
    earth_rate_deg_per_day = SIDEREAL_RATE_deg_per_day - sets.node_rate_deg_per_day()
    return sets.argument_rate_deg_per_day() / earth_rate_deg_per_day


def members_today(system: System, today: ElementSets, payloads: dict[int, Payload]) -> ElementSets:
    """Return the element sets of the satellites of a system."""
    wanted = [turns / days for turns, days in system.cycles]
    is_member = np.array(
        [
            (payload := payloads.get(int(number))) is not None
            and payload.owner in system.owners
            and system_name(payload.name) in system.names
            and payload.status in system.statuses
            and any(abs(rate / turns - 1) < TURNS_TOLERANCE for turns in wanted)
            for number, rate in zip(today.satellite, turns_per_day(today), strict=True)
        ]
    )
    return today.select(is_member)

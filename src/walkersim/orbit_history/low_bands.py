"""Which latitudes the low shells of low inclination serve, and whether they serve all longitudes alike; and
how near the large shells are to a cycle.

`low_bands.csv`: every shell whose satellites stay within 50 degrees of the equator
(`low_shells.named_shells`). What differs between longitudes because the time is short goes away with more
days; what a repeating track makes does not.
`large_shells.csv`: the cycle nearest to the turns per day of each shell of 100 satellites or more.
"""

from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.geometry.satellite_view import highest_served_latitude_deg
from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.daily import DailyElements, latest_elements
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.ground_tracks import nearest_repeat, satellites_seen
from walkersim.orbit_history.held_tables import smallest_arc_deg
from walkersim.orbit_history.low_shells import named_shells
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.service import SEEN_FROM_deg, unevenness
from walkersim.orbit_history.shells import Shell
from walkersim.orbit_history.synchronising import turning_rate_deg_per_day
from walkersim.orbit_history.systems import turns_per_day
from walkersim.orbit_history.track_hold import LIMITS, sidereal_angle_deg

HIGHEST_INCLINATION_OF_BAND_deg = 50.0
SERVED_FROM_deg = 20.0
DAYS_SEEN = 70
DAYS_SEEN_OF_LARGE = 14
MOST_SATS_SEEN_LONG = 100
"""Large shells take long to calculate, and their many satellites even out the longitudes sooner."""
SAMPLE_TIME_s = 120.0
LONGITUDES_deg = np.arange(-180, 180, 10.0)
LEAST_SATS_IN_LARGE_SHELL = 100


def write_low_bands(today: ElementSets, payloads: dict[int, Payload], output: Path) -> list[Path]:
    """Write both tables into a folder."""
    shells = list(named_shells(today, payloads))
    return [
        write_rows(
            output / "low_bands.csv",
            [
                _band_row(name, shell, members)
                for name, shell, members in shells
                if min(shell.inclination_deg, 180 - shell.inclination_deg) < HIGHEST_INCLINATION_OF_BAND_deg
            ],
            "A low shell of today that stays within 50 degrees of the equator: mean satellites at 10 degrees "
            "or higher over num_days, at the longitude that sees fewest and the one that sees most.",
        ),
        write_rows(
            output / "large_shells.csv",
            [_cycle_row(*each) for each in shells if each[1].num_sats >= LEAST_SATS_IN_LARGE_SHELL],
            "A low shell of 100 satellites or more today, and the cycle of up to 30 days nearest to its "
            "turns per day. One element set each: nothing here says that a track is held.",
        ),
    ]


def _band_row(name: str, shell: Shell, members: ElementSets) -> Row:
    """Return what a shell serves. The edge is the highest whole degree that its satellites pass over."""
    num_days = DAYS_SEEN if shell.num_sats <= MOST_SATS_SEEN_LONG else DAYS_SEEN_OF_LARGE
    daily = carried_on(latest_elements(members.in_order(), float(np.median(members.day))), num_days)
    edge_deg = np.floor(min(shell.inclination_deg, 180 - shell.inclination_deg))
    seen = satellites_seen(
        daily, np.array([0.0, edge_deg]), LONGITUDES_deg, SEEN_FROM_deg, SAMPLE_TIME_s
    ).mean.mean(axis=0)
    at_equator, at_edge = unevenness(seen)
    return {
        "name": name,
        "shell": shell.name,
        "num_sats": shell.num_sats,
        "num_days": num_days,
        "turns_per_day": round(float(np.median(turns_per_day(members))), 5),
        "served_to_latitude_deg": round(
            highest_served_latitude_deg(shell.orbit_height_m, shell.inclination_deg, SERVED_FROM_deg), 1
        ),
        "fewest_over_most_at_equator": round(float(at_equator), 3),
        "edge_latitude_deg": edge_deg,
        "fewest_over_most_at_edge": round(float(at_edge), 3),
    }


def carried_on(daily: DailyElements, num_days: int) -> DailyElements:
    """Return the orbits of one moment on each of the next days, turned on by J2 alone, without drag."""
    elapsed_days = np.arange(num_days)[:, None]
    height_m, inclination_deg = daily.orbit_height_m[0], daily.inclination_deg[0]
    node_rate_deg_per_day = node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_m, 0, inclination_deg)
    place_rate_deg_per_day = turning_rate_deg_per_day(height_m, inclination_deg)
    alike = np.ones((num_days, 1))
    return DailyElements(
        daily.day[0] + np.arange(num_days),
        daily.satellite,
        alike * height_m,
        alike * inclination_deg,
        (daily.node_deg[0] + node_rate_deg_per_day * elapsed_days) % 360,
        (daily.argument_of_latitude_deg[0] + place_rate_deg_per_day * elapsed_days) % 360,
    )


def _cycle_row(name: str, shell: Shell, members: ElementSets) -> Row:
    rate = float(np.median(turns_per_day(members)))
    repeat = nearest_repeat(rate, LIMITS.longest_cycle_days)
    day = float(np.median(members.day))
    elapsed_days = day - members.day
    turned_deg = members.argument_of_latitude_deg() + members.argument_rate_deg_per_day() * elapsed_days
    node_deg = members.node_deg + members.node_rate_deg_per_day() * elapsed_days
    earth_turned_deg = sidereal_angle_deg(np.full(len(members), day)) - node_deg
    track_deg = turned_deg * repeat.days / repeat.turns - earth_turned_deg
    spacing_deg = 360 / repeat.turns
    return {
        "name": name,
        "shell": shell.name,
        "num_sats": shell.num_sats,
        "turns_per_day": round(rate, 5),
        "turns": repeat.turns,
        "days": repeat.days,
        "off_by_parts_in_100_000": round(1e5 * (rate / (repeat.turns / repeat.days) - 1), 1),
        "tracks_within_share": round(smallest_arc_deg(track_deg, spacing_deg) / spacing_deg, 2),
    }

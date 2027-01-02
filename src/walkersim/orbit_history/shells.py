"""Shells of a real constellation: one height and one inclination, and the orbital planes in it.

A constellation never has all its satellites in place. Some are being raised after launch, some are spares on
a lower orbit, some are being lowered or have failed. `on_station` tells those in place from the others by a
rule: **within 1 km of the shell's height and 0.05 degrees of its inclination, a week before and a week
after**. Satellites in place are within some tens of metres of it, so the rule is wide, also for the strongest
storm. A satellite on its way would have to cross those 2 km slower than 150 m a day to be counted.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.angle_text import full_angle
from walkersim.orbit_history.daily import DailyElements

HEIGHT_WINDOW_m = 1000.0
INCLINATION_WINDOW_deg = 0.05
DAYS_AROUND = 7
"""Before and after a day on which a satellite counts as on station."""
LEAST_GAP_BETWEEN_PLANES_deg = 1.0
LEAST_SATS_IN_PLANE = 3
"""Fewer satellites at a node are strays: spares, or on their way to another plane."""
NO_PLANE = -1


@dataclass(frozen=True)
class Shell:
    """The height and inclination that many satellites share, and how many do."""

    orbit_height_m: float
    inclination_deg: float
    num_sats: int

    @property
    def name(self) -> str:
        """Return for example "547.5 km, 53.05°".

        A name for a measured shell, whose satellites differ in the third decimal. It is not the statement of
        a design, which would have to keep every digit.
        """
        return f"{self.orbit_height_m / 1000:.1f} km, {full_angle(round(self.inclination_deg, 2))}°"


def find_shells(orbit_height_m: np.ndarray, inclination_deg: np.ndarray, least_sats: int) -> list[Shell]:
    """Return the shells among satellites at one moment, the largest first.

    The satellite with the most others in its window is the centre of the first shell. Those are set aside,
    and the search goes on until no window holds `least_sats`.

    Satellites that are being raised or lowered together can fill a window for a while and are then called a
    shell. So `least_sats` should be more than the number that is ever on its way within 2 km of height.
    """
    is_known = np.isfinite(orbit_height_m)
    height_m, angle_deg = orbit_height_m[is_known], inclination_deg[is_known]
    shells = []
    while len(height_m):
        num_near = np.array(
            [_is_near(height_m, angle_deg, *center).sum() for center in zip(height_m, angle_deg, strict=True)]
        )
        if num_near.max() < least_sats:
            break
        center = int(num_near.argmax())
        is_member = _is_near(height_m, angle_deg, height_m[center], angle_deg[center])
        shells.append(
            Shell(
                float(np.median(height_m[is_member])),
                float(np.median(angle_deg[is_member])),
                int(is_member.sum()),
            )
        )
        height_m, angle_deg = height_m[~is_member], angle_deg[~is_member]
    return shells


def on_station(daily: DailyElements, shell: Shell) -> np.ndarray:
    """Return on which days each satellite is in place in the shell, `[day, satellite]`.

    Days on which its orbit is not known count neither way, but it is not in place on them itself. At the
    first and the last days the week before or after is cut short.
    """
    is_known = np.isfinite(daily.orbit_height_m)
    is_near = _is_near(
        daily.orbit_height_m, daily.inclination_deg, shell.orbit_height_m, shell.inclination_deg
    )
    is_away = is_known & ~is_near
    result = is_known & is_near
    for day in range(len(daily.day)):
        around = slice(max(0, day - DAYS_AROUND), day + DAYS_AROUND + 1)
        result[day] &= ~is_away[around].any(axis=0)
    return result


def _is_near(
    height_m: np.ndarray, inclination_deg: np.ndarray, center_height_m: float, center_inclination_deg: float
) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return (np.abs(height_m - center_height_m) <= HEIGHT_WINDOW_m) & (
            np.abs(inclination_deg - center_inclination_deg) <= INCLINATION_WINDOW_deg
        )


def planes_from_nodes(node_deg: np.ndarray) -> np.ndarray:
    """Return the number of the plane of each satellite, `[satellite]`, counted eastward from the node at 0.

    The nodes are sorted around the equator and cut wherever two neighbours are more than 1 degree apart.
    Strays, and satellites whose node is NaN, get `NO_PLANE`.
    """
    plane = np.full(len(node_deg), NO_PLANE)
    known = np.flatnonzero(np.isfinite(node_deg))
    if len(known) == 0:
        return plane
    order = known[np.argsort(node_deg[known] % 360)]
    in_order_deg = node_deg[order] % 360
    gap_before_deg = np.diff(in_order_deg, prepend=in_order_deg[-1] - 360)
    group = np.cumsum(gap_before_deg > LEAST_GAP_BETWEEN_PLANES_deg)
    group[group == 0] = group[-1]  # what lies just east of 0 belongs to the plane just west of it
    next_plane = 0
    for number in dict.fromkeys(group.tolist()):
        members = order[group == number]
        if len(members) >= LEAST_SATS_IN_PLANE:
            plane[members] = next_plane
            next_plane += 1
    return plane


def plane_nodes_deg(node_deg: np.ndarray, plane: np.ndarray) -> np.ndarray:
    """Return the node of each plane, `[plane]`: the middle one of its satellites' nodes."""
    middle_deg = []
    for number in range(plane.max() + 1):
        members_deg = node_deg[plane == number]
        first_deg = members_deg[0]
        middle_deg.append((first_deg + np.median((members_deg - first_deg + 180) % 360 - 180)) % 360)
    return np.array(middle_deg)


def distances_between_planes_deg(nodes_deg: np.ndarray) -> np.ndarray:
    """Return the distance from each plane to the next one east, `[plane]`. They add up to 360 degrees."""
    in_order_deg = np.sort(nodes_deg % 360)
    return np.diff(in_order_deg, append=in_order_deg[0] + 360)

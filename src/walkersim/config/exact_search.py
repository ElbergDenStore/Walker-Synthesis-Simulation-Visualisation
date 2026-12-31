"""When a search can decide coverage exactly, and what stands in the way when it cannot.

The proof turns all time into one angle and all longitudes into one
(`walkersim/exact_coverage/worst_point.py`). That takes:

- circular two-body orbits of one height: the propagator `kepler`;
- orbits given about the Earth's own axis: `earth_frame = "equator_of_date"`;
- a region that is a band of latitudes, at all longitudes;
- satellites in view as the only requirement, however many, so no `[backhaul]`: ground stations stand at fixed
  longitudes (decision D45).

In all other cases coverage can only be sampled. (`exact_check.py` itself also takes orbits in the axes of the
year 2000, in which the published paper gave them. Its verdict then holds for a year instead of for ever.)
"""


def obstacles_to_proof(
    propagator: str,
    earth_frame: str,
    longitude_range_deg: tuple[float, float],
    has_backhaul: bool,
) -> list[str]:
    """Return why the exact check does not apply, each reason with the setting that removes it; none if it
    does."""
    obstacles = []
    if propagator != "kepler":
        obstacles.append(
            f"with the propagator {propagator!r} the orbits are no circles that repeat (propagator = "
            '"kepler" would do)'
        )
    if earth_frame != "equator_of_date":
        obstacles.append(
            f"in the axes {earth_frame!r} the Earth's axis moves against the orbits (earth_frame = "
            '"equator_of_date" would do)'
        )
    if longitude_range_deg[1] - longitude_range_deg[0] < 360:
        west_deg, east_deg = longitude_range_deg
        obstacles.append(
            f"the region from {west_deg:g} to {east_deg:g} degrees of longitude does not go round the Earth "
            "(longitude_range_deg = [-180, 180] would do)"
        )
    if has_backhaul:
        obstacles.append(
            "ground stations stand at fixed longitudes, so it matters how far the Earth has turned (without "
            "[backhaul] it would do)"
        )
    return obstacles

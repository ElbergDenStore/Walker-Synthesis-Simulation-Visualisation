"""The northern strip that a constellation has to cover to serve places on either side of the equator.

A Walker constellation of circular orbits serves the strip from a to b degrees south exactly when it serves
that from a to b degrees north. Half an orbit later every satellite is at the opposite point, seen from the
Earth's centre. So whatever a place at latitude x sees at some moment, the opposite place, at latitude -x,
sees half an orbit later, and the ellipsoid is the same there. A search asks for a whole strip, at all
longitudes and all times, so the two strips are one question. This does not hold with ground stations, which
are not the same on both sides.
"""

from walkersim.geometry.plane_spacing import latitude_nearest_equator_deg


def northern_image_deg(*latitude_ranges_deg: tuple[float, float]) -> tuple[float, float]:
    """Return the northern strip from the smallest to the largest distance, in degrees of latitude, that any
    point of these `(south, north)` strips has from the equator.

    34 to 47 degrees south together with 55 to 58 degrees north give (34, 58). A strip that reaches across the
    equator starts at 0.
    """
    nearest_deg = min(abs(latitude_nearest_equator_deg(strip)) for strip in latitude_ranges_deg)
    farthest_deg = max(abs(edge_deg) for strip in latitude_ranges_deg for edge_deg in strip)
    return nearest_deg, farthest_deg

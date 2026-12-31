"""Little drawings of the two arrangements of rings, for people who have never seen one: a globe with six.

The rings are circles around a globe, seen from the side. In a drawing, y points down and the globe has a
radius of 30.
"""

from functools import lru_cache

import numpy as np

RING_RADIUS = 35.0
NUM_POINTS = 25
TILT_DEG = {"delta": 58.0, "star": 90.0}
"""Criss-cross rings can have any tilt. This one shows best how they cross."""
FIRST_RING_DEG = {"delta": 20.0, "star": 15.0}
"""Where the first of the rings crosses the equator, so that none is seen edge on."""
SPREAD_DEG = {"delta": 360.0, "star": 180.0}
"""Criss-cross rings cross the equator all the way around the Earth, side-by-side rings within half of it: the
other half of each is there already."""
NUM_RINGS = 6


@lru_cache(maxsize=2)
def ring_paths(kind: str) -> list[tuple[str, str]]:
    """Return each ring of an arrangement, "delta" or "star", as the `d` of two SVG paths: the half behind the
    globe and the half in front of it."""
    tilt = np.radians(TILT_DEG[kind])
    crossings_deg = FIRST_RING_DEG[kind] + SPREAD_DEG[kind] / NUM_RINGS * np.arange(NUM_RINGS)
    paths = []
    for crossing in np.radians(crossings_deg):
        # Each ring is cut where it passes the edge of the globe: there `_toward_viewer` is 0.
        start = np.arctan2(np.cos(crossing), np.sin(crossing) * np.cos(tilt))
        halves = [start + np.linspace(first, first + np.pi, NUM_POINTS) for first in (0, np.pi)]
        front, behind = sorted(
            halves, key=lambda along: -_toward_viewer(along, crossing, tilt)[NUM_POINTS // 2]
        )
        paths.append((_path(behind, crossing, tilt), _path(front, crossing, tilt)))
    return paths


def _toward_viewer(along: np.ndarray, crossing: float, tilt: float) -> np.ndarray:
    """Return how far points of a ring are in front of the middle of the globe, in radii of the ring."""
    return np.cos(along) * np.cos(crossing) - np.sin(along) * np.sin(crossing) * np.cos(tilt)


def _path(along: np.ndarray, crossing: float, tilt: float) -> str:
    x = np.cos(along) * np.sin(crossing) + np.sin(along) * np.cos(crossing) * np.cos(tilt)
    y = -np.sin(along) * np.sin(tilt)
    points = [f"{RING_RADIUS * a:.1f} {RING_RADIUS * b:.1f}" for a, b in zip(x, y, strict=True)]
    return f"M{'L'.join(points)}"

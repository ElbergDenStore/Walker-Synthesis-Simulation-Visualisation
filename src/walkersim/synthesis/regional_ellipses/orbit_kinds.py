"""The kinds of orbit that are searched, and between which limits."""

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from walkersim.exact_coverage.ellipse_pattern import Layout
from walkersim.geometry.repeating_ellipse import CRITICAL_INCLINATIONS_deg, highest_eccentricity
from walkersim.geometry.repeating_track import RepeatingTrack

LOWEST_PERIGEE_km = 500.0
"""The lowest orbit height of the paper's search. Below it the air takes satellites down within a few
years."""

Shape = Literal["circle", "still apogee", "held apogee"]
"""What is open besides the place over the Earth.

- `circle`: the inclination.
- `still apogee`: eccentricity and argument of perigee, at 63.43 or 116.57 degrees, where the flattened Earth
  leaves the apogee over its latitude.
- `held apogee`: eccentricity, argument of perigee and every inclination. The satellites have to work against
  the turning of the apogee."""


WORDS = {"still apogee": "ellipse, apogee stays", "held apogee": "ellipse, apogee held"}
"""What figures and documents call these shapes."""


def in_words(orbit: str) -> str:
    """Return the name of a kind of orbit in the tables as figures and documents write it."""
    for shape, words in WORDS.items():
        orbit = orbit.replace(f", {shape}", f" {words}")
    return orbit.replace(", circle", " circle")


@dataclass(frozen=True)
class OrbitKind:
    """One kind of orbit: how often it goes around, and what is open."""

    track: RepeatingTrack
    shape: Shape
    lowest_perigee_km: float = LOWEST_PERIGEE_km

    def __str__(self) -> str:
        hours = 24 * self.track.days / self.track.turns
        return f"{hours:g} h, {self.shape}"

    def limits(self, layout: Layout) -> list[np.ndarray]:
        """Return the values to search, as tables `[(eccentricity, inclination, argument of perigee, first
        node), (first, last)]` with angles in radians: two for `still apogee`, one otherwise.

        The pattern on m tracks is the same again, at another time, after 360 / (R m) degrees of longitude.
        """
        node = (0.0, 2 * math.pi / (self.track.turns * layout.num_tracks(self.track)))
        any_perigee, any_inclination = (0.0, 2 * math.pi), (0.0, math.pi)
        if self.shape == "circle":
            return [np.array([(0.0, 0.0), any_inclination, (0.0, 0.0), node])]
        eccentricity = (0.0, highest_eccentricity(self.track, self.lowest_perigee_km * 1e3))
        if self.shape == "held apogee":
            return [np.array([eccentricity, any_inclination, any_perigee, node])]
        return [
            np.array([eccentricity, (critical, critical), any_perigee, node])
            for critical in np.radians(CRITICAL_INCLINATIONS_deg)
        ]


PERIODS = {
    "24 h": RepeatingTrack(1),
    "16 h": RepeatingTrack(3, 2),
    "12 h": RepeatingTrack(2),
    "8 h": RepeatingTrack(3),
    "6 h": RepeatingTrack(4),
    "4 h": RepeatingTrack(6),
    "3 h": RepeatingTrack(8),
}
"""By the time of one turn. Each track closes after one day, that of 16 hours after two."""

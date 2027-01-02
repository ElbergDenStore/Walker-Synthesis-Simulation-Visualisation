"""Choosing satellites on repeating tracks so that some places always have one in view: a covering problem.

**What is chosen from.** A *train* is n satellites that follow each other on one track at equal distances. It
has a place on a grid: one of some tracks between two crossings, and one of some positions along the track.
All places on the grid together are one large Walker Delta on many tracks. So any choice of trains is that
pattern with most of its satellites taken away. With n = 1 every satellite is chosen for itself. With a larger
n the picture over the region repeats n times as often, which makes the problem n times smaller and leaves
fewer choices.

**What must be covered.** Every place at every step of time of one such repetition. A train covers a step if
it always has a satellite in view from its beginning to its end. It is looked at every eighth of a step, and
the margin there must be as large as what it can lose until half-way to the next look (`margin.py`). So these
places are covered without a gap. Other places are for the exact check (`irregular.py`).

**How it is chosen.** First greedily: always the train that covers most of what is still open. Then by local
search: a train is taken away, and another is put where it covers one of the open steps, chosen for what it
covers in all. Steps that stay open for long count more and more, so that the search does not go around in
circles. Whenever nothing is open, one train fewer has to do. (Weighting of this kind is a usual method for
covering problems: Gao et al., "An efficient local search heuristic with row weighting for the unicost set
covering problem", European Journal of Operational Research 246, 2015.) It finds good choices, and proves
nothing about better ones.
"""

import math
from typing import NamedTuple

import numpy as np

from walkersim._core import CircularOrbit
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.region_check import PatternOverEarth, Region, geometry_over_earth
from walkersim.geometry.repeating_track import RepeatingTrack

LOOKS_PER_STEP = 8
REST = 2
"""For so many moves a train that was just put in stays."""


class Train(NamedTuple):
    """Where a train is on the grid."""

    track: int
    position: int


class TrainGrid:
    """All trains of a given length at one inclination, and the places that they have to serve."""

    def __init__(
        self,
        track: RepeatingTrack,
        region: Region,
        inclination_deg: float,
        sats_per_train: int,
        places_deg: list[tuple[float, float]],
    ) -> None:
        """`places_deg` are latitudes and longitudes. The grid has steps of about one degree."""
        self._track, self._inclination = track, math.radians(inclination_deg)
        self._sats_per_train = sats_per_train
        self._orbit_radius_m = EARTH_RADIUS_EQUATOR_m + track.orbit_height_m(inclination_deg)
        self._geometry = geometry_over_earth(self._orbit_radius_m, region, track)
        self.num_tracks = round(track.crossing_distance_deg)
        # A whole number of positions for each turn, so that the grid closes and is a Walker Delta.
        self.num_steps = track.turns * math.ceil(360 / sats_per_train)
        self._step = 2 * math.pi * track.turns / sats_per_train / self.num_steps
        self._is_covered = np.zeros((self.num_tracks, 0, self.num_steps), dtype=bool)
        """`[track, place, step]`, by the train at position 0 of each track."""
        self.add_places(places_deg)

    @property
    def num_sats_of_grid(self) -> int:
        """Satellites of the Walker Delta that the trains are chosen from."""
        return self.num_tracks * self.num_steps * self._sats_per_train

    @property
    def can_serve_every_place(self) -> bool:
        """Whether there is any train that each place ever sees."""
        return bool(self._is_covered.any(axis=(0, 2)).all())

    def add_places(self, places_deg: list[tuple[float, float]]) -> None:
        """Ask for more places to be served."""
        times = np.arange(self.num_steps * LOOKS_PER_STEP) * self._step / LOOKS_PER_STEP
        points = np.array([(*np.radians(place), time) for place in places_deg for time in times])
        lost_between_looks = self._geometry.rate_per_orbit_angle * self._step / LOOKS_PER_STEP / 2
        new = np.zeros((self.num_tracks, len(places_deg), self.num_steps), dtype=bool)
        for track in range(self.num_tracks):
            pattern = PatternOverEarth(self.orbits([Train(track, 0)]), self._track)
            in_view = self._geometry.margin(pattern.highest_satellite(points)) >= lost_between_looks
            in_view = in_view.reshape(len(places_deg), -1)
            all_looks = [np.roll(in_view, -look, axis=1) for look in range(LOOKS_PER_STEP + 1)]
            new[track] = np.all(all_looks, axis=0)[:, ::LOOKS_PER_STEP]
        self._is_covered = np.concatenate([self._is_covered, new], axis=1)
        self._spectrum = np.fft.rfft(self._is_covered, axis=2)

    def orbits(self, trains: list[Train]) -> list[CircularOrbit]:
        """Return the orbit of every satellite, its node counted from Greenwich at phase 0."""
        orbits = []
        for train in trains:
            crossing = train.track * 2 * math.pi / self._track.turns / self.num_tracks
            for number in range(self._sats_per_train):
                along_track = (train.position + number * self.num_steps) * self._step
                # Who is further along the track was at the crossing earlier. Until then the Earth has turned
                # east under its plane, so the plane now stands further west over it.
                node = crossing - self._track.days_per_turn * along_track
                orbits.append(
                    CircularOrbit(
                        self._orbit_radius_m,
                        self._inclination,
                        node % (2 * math.pi),
                        along_track % (2 * math.pi),
                    )
                )
        return orbits

    def completed(self, trains: list[Train]) -> list[Train]:
        """Return the trains with more of them, chosen greedily, until every step of every place is covered.
        That needs `can_serve_every_place`."""
        trains = list(trains)
        num_covering = self._num_covering(trains)
        while (num_covering == 0).any():
            trains.append(_best(self._worth(num_covering == 0)))
            num_covering += self._steps_of(trains[-1])
        return trains

    def with_fewer(self, trains: list[Train], num_moves: int, random: np.random.Generator) -> list[Train]:
        """Return the smallest choice that covers everything and is met within so many moves."""
        best, trains = list(trains), list(trains)
        steps = [self._steps_of(train) for train in trains]
        num_covering = self._num_covering(trains)
        weights = np.ones(num_covering.shape)
        rests_until: dict[Train, int] = {}
        for move in range(num_moves):
            is_complete = (num_covering > 0).all()
            if is_complete:
                best = list(trains)
                if len(trains) == 1:
                    break
            loss = [
                (weights * (own & (num_covering == 1))).sum()
                if is_complete or rests_until.get(train, 0) <= move
                else math.inf
                for train, own in zip(trains, steps, strict=True)
            ]
            least = int(np.argmin(loss))
            removed = trains.pop(least)
            num_covering -= steps.pop(least)
            if is_complete:
                continue
            is_open = num_covering == 0
            place, step = random.choice(np.argwhere(is_open))
            worth = self._worth(weights * is_open)
            worth[~np.roll(self._is_covered[:, place], -step, axis=1)] = -1  # it must cover that step
            worth[removed] = -1
            trains.append(_best(worth))
            steps.append(self._steps_of(trains[-1]))
            num_covering += steps[-1]
            rests_until[trains[-1]] = move + REST
            weights += num_covering == 0
        return best

    def _steps_of(self, train: Train) -> np.ndarray:
        """Return which steps a train covers, `[place, step]`: a later position does the same earlier."""
        return np.roll(self._is_covered[train.track], -train.position, axis=1)

    def _num_covering(self, trains: list[Train]) -> np.ndarray:
        """Return how many trains cover each step, `[place, step]`."""
        num_covering = np.zeros(self._is_covered.shape[1:], dtype=int)
        for train in trains:
            num_covering += self._steps_of(train)
        return num_covering

    def _worth(self, weights: np.ndarray) -> np.ndarray:
        """Return the sum of the weights `[place, step]` that each train covers, `[track, position]`. It is a
        correlation in time, which the Fourier transform gives for all positions at once. The weights are
        whole numbers, so rounding takes out its errors, and the choice is the same on every machine.

        The transform is NumPy's. SciPy's leaves threads running in the process, and a later `fork` of a
        process with threads can hang."""
        spectrum = np.conj(np.fft.rfft(weights, axis=1))[None] * self._spectrum
        return np.rint(np.fft.irfft(spectrum.sum(axis=1), self.num_steps, axis=1))


def _best(worth: np.ndarray) -> Train:
    return Train(*(int(number) for number in np.unravel_index(worth.argmax(), worth.shape)))

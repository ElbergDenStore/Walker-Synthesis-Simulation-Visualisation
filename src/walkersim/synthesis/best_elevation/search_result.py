"""What is known of the best elevations: of one kind at one orbit height, of one height, and of all.

`designs` is the choice between fewer planes and a higher elevation, and `none_reaches_deg` is the other side
of each answer: what is proven to be out of reach. The search may still be running, or have been stopped: then
`is_finished` is False. `result_files.py` writes and reads all this.

What is proven is decided here and nowhere else. The command (`report.py`) and the website
(`web/elevation_words.py`) each have their own sentences, and ask here which of them is true.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from walkersim.config.smallest_search import BestElevationConfig
from walkersim.synthesis.best_elevation.search import (
    ElevationAnswer,
    PlaneLimit,
    RatedDesign,
    is_a_step_below,
)

HORIZON_deg = 0.0
"""Where the search begins. A satellite below the horizon serves nobody, so nothing lower is an answer, and a
limit of 0 says that none keeps enough satellites above the horizon."""

STOPPED = "stopped"
"""Nothing was found before the search was stopped."""
NO_ORBIT_COMES_NEAR = "no orbit comes near"
"""No number of satellites is enough: no orbit allowed comes near enough to every latitude."""
NONE_ABOVE_THE_HORIZON = "none above the horizon"
"""It is proven that so many satellites never keep enough above the horizon."""
SOME_UNDECIDED = "some undecided"
"""Nothing was found, but for some constellations it could not be decided whether they stay above the
horizon."""

NOT_BEGUN = "not begun"
ONLY_BEGUN = "only begun"
"""Some design is known, but not even one plane is settled."""
SETTLED_IN_PART = "settled in part"
"""Every layout with up to `planes_settled` planes is settled."""
FINISHED = "finished"
"""How far the search of one kind has come."""


@dataclass(frozen=True)
class KindResult:
    """What is known of one kind of constellation at one orbit height."""

    kind: str
    answer: ElevationAnswer
    """With at most the number of satellites asked for."""
    fewest_at_horizon: int | None
    """With fewer satellites than this none of this kind, at the inclinations searched, covers, however low
    a satellite may stand; None if no number is enough. A bound: more may be needed."""
    search_time_s: float
    """Of a search that was stopped, up to what it found last or to the last number of planes settled."""

    @property
    def is_finished(self) -> bool:
        """False while it is searched, and if the search was stopped: see `ElevationAnswer.planes_settled`."""
        return self.answer.is_finished

    @property
    def how_far(self) -> str:
        """How far the search of this kind has come: `NOT_BEGUN` or another of the constants above."""
        if self.is_finished:
            return FINISHED
        if self.answer.planes_settled:
            return SETTLED_IN_PART
        return ONLY_BEGUN if self.answer.designs else NOT_BEGUN

    def none_covers(self, num_planes: float = math.inf) -> bool:
        """Return whether it is proven that none of this kind with up to `num_planes` planes keeps enough
        satellites above the horizon. False where not all of them are settled."""
        return self.answer.none_reaches_deg(num_planes) == HORIZON_deg


def not_searched_yet(kind: str, fewest_at_horizon: int | None) -> KindResult:
    """Return the result of a kind before its search begins at the horizon."""
    nothing = ElevationAnswer((), (PlaneLimit(0, HORIZON_deg),), planes_settled=0)
    return KindResult(kind, nothing, fewest_at_horizon, search_time_s=0.0)


@dataclass(frozen=True)
class HeightResult:
    """What a search found at one orbit height."""

    orbit_height_km: float
    kinds: tuple[KindResult, ...]
    uses_all: RatedDesign | None
    """The best design of all kinds with exactly the number of satellites asked for, None if there is none.
    It is looked for last, so nothing is known of it before the search is finished."""
    none_that_uses_all_reaches_deg: float
    """The other side of that, as the search for that design has proven it: an elevation that is out of reach.
    Without such a design, 0 if it is proven that there is none, and more if for some it could not be decided.
    Before the search is finished, `HIGHEST_deg`, which nothing reaches. `none_with_all_reaches_deg` is what
    may be said of it."""
    uses_all_time_s: float
    """How long it took to look for that design, if the best one has fewer satellites."""
    made_with: dict[str, Any]
    """Commit, package versions and number of processors."""
    is_finished: bool
    """False while it is searched, and if the search was stopped. All designs are proven all the same."""

    @property
    def designs(self) -> list[RatedDesign]:
        """The choice between fewer planes and a higher elevation: the designs of all kinds that no other
        beats, the fewest planes first. Each has a higher elevation than all with as few planes."""
        kept: list[RatedDesign] = []
        everything = [rated for kind in self.kinds for rated in kind.answer.designs]
        for rated in sorted(everything, key=lambda one: (one.design.num_planes, -one.min_elevation_deg)):
            if not kept or rated.min_elevation_deg > kept[-1].min_elevation_deg:
                kept.append(rated)
        return kept

    @property
    def best(self) -> RatedDesign | None:
        """The design with the highest elevation, or None if there is none."""
        return self.designs[-1] if self.designs else None

    @property
    def planes_settled(self) -> int | None:
        """Every layout of every kind with so many planes or fewer is settled; None if all are."""
        settled = [kind.answer.planes_settled for kind in self.kinds if not kind.is_finished]
        return min(settled, default=None)

    @property
    def is_answered(self) -> bool:
        """Whether every kind was searched to its end. Then `best` is the answer, and at most what exactly all
        satellites do is still open."""
        return self.planes_settled is None

    @property
    def why_no_answer(self) -> str | None:
        """Why there is no `best`: `STOPPED` or another of the constants above. None if there is one."""
        if self.best is not None:
            return None
        if not self.is_answered:
            return STOPPED
        if all(kind.fewest_at_horizon is None for kind in self.kinds):
            return NO_ORBIT_COMES_NEAR
        return NONE_ABOVE_THE_HORIZON if self.none_covers() else SOME_UNDECIDED

    @property
    def fewest_at_horizon(self) -> int | None:
        """With fewer satellites than this none of the kinds and inclinations searched covers, however low a
        satellite may stand: a bound, more may be needed. Others may do with fewer: a Delta where only Stars
        were searched. None if no number is enough."""
        return min((kind.fewest_at_horizon for kind in self.kinds if kind.fewest_at_horizon), default=None)

    def is_proven_best(self, rated: RatedDesign) -> bool:
        """Return whether one of `designs` is proven to be the best of all kinds with as many planes or fewer:
        all of these are settled, and none reaches one step more."""
        return is_a_step_below(rated, self.none_reaches_deg(rated.design.num_planes))

    @property
    def every_line_is_best(self) -> bool:
        """Whether that is proven of each of `designs`. False without a design."""
        return bool(self.designs) and all(map(self.is_proven_best, self.designs))

    @property
    def lines_in_doubt(self) -> list[RatedDesign]:
        """Those of `designs` that may not be the best though everything with as many planes or fewer is
        settled: for some it could not be decided."""
        settled = [rated for rated in self.designs if self.is_settled(rated.design.num_planes)]
        return [rated for rated in settled if not self.is_proven_best(rated)]

    @property
    def has_proven_best(self) -> bool:
        """Whether `best` is proven to be the best of all kinds with any number of planes. False without a
        design."""
        return is_a_step_below(self.best, self.none_reaches_deg())

    @property
    def has_proven_best_of_all_satellites(self) -> bool:
        """Whether `uses_all` is proven to be the best with exactly so many satellites. False without such a
        design."""
        return is_a_step_below(self.uses_all, self.none_with_all_reaches_deg)

    @property
    def none_with_all_reaches_deg(self) -> float:
        """An elevation that none with exactly so many satellites reaches. What none with at most so many
        reaches is out of reach for these too, so it is never higher than that."""
        return min(self.none_that_uses_all_reaches_deg, self.none_reaches_deg())

    @property
    def none_with_all_covers(self) -> bool:
        """Whether it is proven that none with exactly so many satellites keeps enough of them above the
        horizon."""
        return self.none_with_all_reaches_deg == HORIZON_deg

    @property
    def limit_with_fewer_planes(self) -> PlaneLimit | None:
        """What is proven of fewer planes than those of every design. If `none_covers` with so many, none of
        them keeps enough satellites above the horizon; if not, it could not be decided for some whether they
        do less. None if there are no fewer planes, or if not all of them are settled, or without a design."""
        fewer = self.designs[0].design.num_planes - 1 if self.designs else 0
        return PlaneLimit(fewer, self.none_reaches_deg(fewer)) if fewer and self.is_settled(fewer) else None

    @property
    def has_fewest_planes(self) -> bool:
        """Whether the first design is proven to have the fewest planes with which at most so many satellites
        keep enough above the horizon. False without a design."""
        return bool(self.designs) and self.none_covers(self.designs[0].design.num_planes - 1)

    @property
    def open_limits(self) -> list[PlaneLimit]:
        """The numbers of planes for which the two sides of the answer are more than a step apart, because a
        question could not be decided: none with so many or fewer reaches the elevation given, and the best
        design among them stays more than a step below it.

        A number of planes without a design of its own is here too, if an undecided layout raised the limit
        there. Where more planes change neither side, only the fewest are given. Numbers of planes that are
        not settled are not here, nor those below every design, which `limit_with_fewer_planes` is for."""
        open_sides: dict[tuple[float, float], PlaneLimit] = {}
        for num_planes in sorted({limit.num_planes for kind in self.kinds for limit in kind.answer.limits}):
            best, limit = self._both_sides(num_planes)
            if best is not None and not is_a_step_below(best, limit.elevation_deg):
                open_sides.setdefault((best.min_elevation_deg, limit.elevation_deg), limit)
        return list(open_sides.values())

    def _both_sides(self, num_planes: int) -> tuple[RatedDesign | None, PlaneLimit]:
        """Return the best design with up to so many planes, and the limit that none of them reaches. None for
        the design if there is none, or if not all of them are settled."""
        limit = PlaneLimit(num_planes, self.none_reaches_deg(num_planes))
        designs = [rated for rated in self.designs if rated.design.num_planes <= num_planes]
        return (designs[-1] if designs and self.is_settled(num_planes) else None), limit

    def is_settled(self, num_planes: int) -> bool:
        """Return whether every layout of every kind with so many planes or fewer is settled."""
        return self.planes_settled is None or num_planes <= self.planes_settled

    def none_reaches_deg(self, num_planes: float = math.inf) -> float:
        """Return an elevation that no design of any kind reaches with up to `num_planes` planes. It is 90
        degrees where not all of them are settled, because the search is not finished."""
        return max(kind.answer.none_reaches_deg(num_planes) for kind in self.kinds)

    def none_covers(self, num_planes: float = math.inf) -> bool:
        """Return whether it is proven that none of any kind with up to `num_planes` planes keeps enough
        satellites above the horizon. False where not all of them are settled."""
        return all(kind.none_covers(num_planes) for kind in self.kinds)


@dataclass(frozen=True)
class BestElevationResult:
    """A search as read from its folder, whether it is over or not."""

    folder: Path
    config: BestElevationConfig
    heights: tuple[HeightResult, ...]
    """The orbit heights whose search has begun, lowest first."""

    @property
    def is_finished(self) -> bool:
        """Whether every orbit height was searched to its end."""
        return self.num_heights_finished == len(set(self.config.orbit_height_values_km()))

    @property
    def is_answered(self) -> bool:
        """Whether `best` is the answer, although what exactly all satellites do may still be open."""
        has_every_height = len(self.heights) == len(set(self.config.orbit_height_values_km()))
        return has_every_height and all(height.is_answered for height in self.heights)

    @property
    def num_heights_finished(self) -> int:
        """How many orbit heights were searched to their end."""
        return sum(height.is_finished for height in self.heights)

    @property
    def best(self) -> RatedDesign | None:
        """The design with the highest elevation of all orbit heights; of several, the lowest."""
        found = [height.best for height in self.heights if height.best is not None]
        return max(found, key=lambda rated: rated.min_elevation_deg, default=None)

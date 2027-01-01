"""What the search learns about one candidate: accepted, or rejected with the place and time of a gap.

There are two ways to find out, and both return an `Evaluation`: `exact_evaluation.py` decides with a proof,
`sampled_evaluation.py` simulates chosen users and times in stages. The exact way counts as one stage,
`exact`. A sample is one place on the ground at one time.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

UNDECIDED = -2
"""In `Rejection.stage`: the exact check found neither a proof nor a gap that the simulation confirms. The
candidate does not count as covering, nor as rejected. The rest of the record is then the place of the lowest
margin."""

SEEN_CLOSER = -1
"""In `Rejection.start_time`: the gap is not from one of the random start times of a stage but from the closer
look at a design before it is shown (`closer_look.py`), which starts at `SynthesisConfig.start_time_utc`."""


@dataclass(frozen=True)
class Rejection:
    """Why a candidate was not accepted: where and when a user had no satellite."""

    stage: int
    """Index of the stage that found the gap, or `UNDECIDED`."""
    start_time: int
    """Index of the start time from which it was found; 0 for the exact way, which has only one; or
    `SEEN_CLOSER`."""
    num_samples: int
    """Samples that were looked at until then, over all stages and start times."""
    start_time_utc: datetime
    """That start time itself. The orbits are given for this moment."""
    seconds_since_start: float
    """When the user had no satellite. Not rounded: with the place and the design, it shows the gap again in a
    simulation, however shallow the gap is."""
    latitude_deg: float
    longitude_deg: float
    best_elevation_deg: float
    """Elevation of the satellite that stood highest for the user. If `config.min_satellites_in_view` is k, of
    the k-th highest, which was missing."""
    num_in_view: int
    """Satellites above the minimum elevation, none of which reached a ground station as `config.backhaul`
    requires. 0 if the user saw no satellite at all, which is the only reason without a backhaul. An exact
    search has no backhaul and always says 0, also if some satellites were in view, but fewer than needed."""

    @property
    def time_utc(self) -> datetime:
        """The time of the gap for a reader, to the microsecond. A satellite moves 7 mm in one, which can
        close a gap of 1e-7 degrees."""
        return self.start_time_utc + timedelta(seconds=self.seconds_since_start)


@dataclass(frozen=True)
class Evaluation:
    """The path of one candidate. The lists are `[stage]`, with NaN or 0 for a stage that was not reached."""

    rejection: Rejection | None
    """None if the candidate was accepted."""
    coverage_pct: list[float]
    """Coverage of the worst-covered user, the lowest over the start times. Also NaN if the stage ended at the
    first gap, because the coverage was then not counted."""
    num_samples: list[int]
    evaluation_time_s: list[float]
    margin_deg: float | None = None
    """For a candidate that was proven to cover: no place has a smaller margin at any time. The margin is the
    central angle by which the footprints of the satellites could shrink, see `exact_coverage/margin.py`."""


def margin_text(margin_deg: float | None) -> str:
    """Return a proven margin with four decimals, rounded down so that it stays proven; "" without one."""
    if margin_deg is None or math.isnan(margin_deg):
        return ""
    return f"{math.floor(margin_deg * 1e4) / 1e4:.4f}"

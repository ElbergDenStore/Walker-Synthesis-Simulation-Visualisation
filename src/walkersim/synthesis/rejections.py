"""Why candidates were rejected: a table with one row per candidate, and a summary per number of satellites.

A sweep rejects hundreds of thousands of candidates. The table holds each of them in about 8 bytes on disk;
the summary is a few lines per size and is what `walkersim synthesize grid --verbose` shows.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import h5py
import numpy as np

from walkersim.angle_text import full_angle
from walkersim.synthesis.evaluation import UNDECIDED, Evaluation

NOT_REJECTED = -1
"""In the column `stage` of a candidate that passed everything. Its other columns are then 0 or NaN."""

REJECTION_DTYPE = np.dtype(
    [
        ("stage", np.int8),
        ("start_time", np.int8),
        ("num_samples", np.int64),
        ("time_utc", "datetime64[ms]"),
        ("seconds_since_start", np.float64),
        ("latitude_deg", np.float64),
        ("longitude_deg", np.float64),
        ("best_elevation_deg", np.float64),
        ("num_in_view", np.int16),
    ]
)
"""The fields of `evaluation.Rejection` as columns. `time_utc` is for a reader. To simulate a gap again, take
`seconds_since_start`: in the millisecond to which `time_utc` is cut, a satellite moves by 7 m."""

NUM_LATITUDE_BANDS = 6


def rejection_table(evaluations: Sequence[Evaluation]) -> np.ndarray:
    """Return why each candidate was rejected, or left undecided, `[candidate]` of `REJECTION_DTYPE`."""
    table = np.zeros(len(evaluations), REJECTION_DTYPE)
    table["stage"] = NOT_REJECTED
    for name in ("seconds_since_start", "latitude_deg", "longitude_deg", "best_elevation_deg"):
        table[name] = np.nan
    for row, evaluation in enumerate(evaluations):
        rejection = evaluation.rejection
        if rejection is not None:
            table[row] = (
                rejection.stage,
                rejection.start_time,
                rejection.num_samples,
                rejection.time_utc.replace(tzinfo=None),  # NumPy's dates are UTC and take no time zone
                rejection.seconds_since_start,
                rejection.latitude_deg,
                rejection.longitude_deg,
                rejection.best_elevation_deg,
                rejection.num_in_view,
            )
    return table


@dataclass(frozen=True)
class ClosestCandidate:
    """The rejected candidate that survived the most samples, and the gap that ended it."""

    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float
    stage: str
    start_time: int
    """Counted from 0, or `SEEN_CLOSER`."""
    num_samples: int
    time_utc: str
    latitude_deg: float
    longitude_deg: float
    best_elevation_deg: float
    num_in_view: int = 0
    """Satellites that the user saw at the gap, none of them connected to a ground station."""
    seconds_since_start: float | None = None
    """The time of the gap, not rounded, counted from the start time from which it was found. None in a file
    of a search made before this was stored; `time_utc` is then all there is."""


@dataclass(frozen=True)
class SizeSummary:
    """What happened to all candidates with the same number of satellites."""

    num_sats: int
    num_passed: int
    num_rejected: tuple[int, ...]
    """Candidates rejected in each stage, `[stage]`."""
    median_samples_to_rejection: float | None
    gaps_per_latitude_band: tuple[int, ...]
    """How many first gaps lay in each of six bands of the region, from south to north. The bands have equal
    width in latitude, not equal area."""
    closest: ClosestCandidate | None
    """None, like the median, if nothing was rejected."""
    num_without_backhaul: int = 0
    """Of the candidates rejected, how many because of a user who saw satellites, but none that was connected
    to a ground station. The first gaps of the others were of users who saw no satellite."""
    num_undecided: int = 0
    """Candidates for which the exact check found neither a proof nor a gap. They count as neither passed nor
    rejected."""


def size_from_json(values: dict[str, Any]) -> SizeSummary:
    """Return a summary from the dictionary that `dataclasses.asdict` made of it, read back from JSON."""
    lists = {name: tuple(values[name]) for name in ("num_rejected", "gaps_per_latitude_band")}
    closest = values["closest"] and ClosestCandidate(**values["closest"])
    return SizeSummary(**{**values, **lists, "closest": closest})


def summarise_size(
    candidates: np.ndarray,
    rejections: np.ndarray,
    stage_names: Sequence[str],
    latitude_range_deg: tuple[float, float],
) -> SizeSummary:
    """Return the summary of candidates that all have the same number of satellites.

    `candidates` and `rejections` are `[candidate]`, of `CANDIDATE_DTYPE` and `REJECTION_DTYPE`.
    """
    is_rejected = rejections["stage"] >= 0
    rejected = rejections[is_rejected]
    gaps_per_band, _ = np.histogram(
        rejected["latitude_deg"], bins=NUM_LATITUDE_BANDS, range=latitude_range_deg
    )
    return SizeSummary(
        num_sats=int(candidates["num_sats"][0]),
        num_passed=int(np.count_nonzero(rejections["stage"] == NOT_REJECTED)),
        num_rejected=tuple(np.bincount(rejected["stage"], minlength=len(stage_names)).tolist()),
        median_samples_to_rejection=float(np.median(rejected["num_samples"])) if len(rejected) else None,
        gaps_per_latitude_band=tuple(gaps_per_band.tolist()),
        closest=_closest_candidate(candidates[is_rejected], rejected, stage_names) if len(rejected) else None,
        num_without_backhaul=int(np.count_nonzero(rejected["num_in_view"])),
        num_undecided=int(np.count_nonzero(rejections["stage"] == UNDECIDED)),
    )


def _closest_candidate(
    candidates: np.ndarray, rejections: np.ndarray, stage_names: Sequence[str]
) -> ClosestCandidate:
    row = int(np.argmax(rejections["num_samples"]))
    candidate, rejection = candidates[row], rejections[row]
    return ClosestCandidate(
        **{
            name: candidate[name].item()
            for name in ("num_planes", "sats_per_plane", "inclination_deg", "phasing")
        },
        stage=stage_names[rejection["stage"]],
        start_time=int(rejection["start_time"]),
        num_samples=int(rejection["num_samples"]),
        time_utc=f"{rejection['time_utc']}Z",
        latitude_deg=float(rejection["latitude_deg"]),
        longitude_deg=float(rejection["longitude_deg"]),
        best_elevation_deg=float(rejection["best_elevation_deg"]),
        num_in_view=int(rejection["num_in_view"]),
        seconds_since_start=float(rejection["seconds_since_start"]),
    )


def describe_size(summary: SizeSummary, latitude_range_deg: tuple[float, float]) -> str:
    """Return the summary as one line for the log."""
    num_rejected = sum(summary.num_rejected)
    num_candidates = num_rejected + summary.num_passed + summary.num_undecided
    text = f"{summary.num_sats} satellites: {num_candidates} candidates, no gap found in {summary.num_passed}"
    if summary.num_undecided:
        text += f", {summary.num_undecided} undecided"
    if summary.closest is None:
        return text

    edges_deg = np.linspace(*latitude_range_deg, NUM_LATITUDE_BANDS + 1)
    band = int(np.argmax(summary.gaps_per_latitude_band))
    share_pct = 100 * summary.gaps_per_latitude_band[band] / num_rejected
    closest = summary.closest
    per_stage = "per stage: " if len(summary.num_rejected) > 1 else ""
    reasons = closest_reason = ""
    if summary.num_without_backhaul:
        num_nothing_in_view = num_rejected - summary.num_without_backhaul
        reasons = f"{num_nothing_in_view} for a user with no satellite in view, "
        reasons += f"{summary.num_without_backhaul} for one with only unconnected satellites in view; "
    if closest.num_in_view:
        closest_reason = f", {closest.num_in_view} in view but none connected to a ground station"
    return (
        f"{text}; rejected {per_stage}{' / '.join(map(str, summary.num_rejected))}, "
        f"half of them within {summary.median_samples_to_rejection:.0f} samples; {reasons}"
        f"most gaps at latitude {edges_deg[band]:.1f} to {edges_deg[band + 1]:.1f} ({share_pct:.0f} %); "
        f"closest: {closest.num_planes} x {closest.sats_per_plane}, phasing {closest.phasing:g}, "
        f"{full_angle(closest.inclination_deg)} degrees, a gap after {closest.num_samples:,} samples "
        f"at latitude {closest.latitude_deg:.1f}, best elevation {closest.best_elevation_deg:.4f} degrees"
        f"{closest_reason}"
    )


def write_candidate_table(
    path: Path, candidates: np.ndarray, rejections: np.ndarray, stage_names: Sequence[str]
) -> None:
    """Write one row per candidate that was tested to an HDF5 file, one compressed dataset per column.

    The row of a candidate that passed has the stage -1, that of an undecided one -2. `time_utc_ms` is the
    time of the gap in milliseconds since 1970-01-01 UTC, for a reader. The design, the place and
    `seconds_since_start` are stored in full, so that a simulation from the same start time shows the gap
    again. The attribute `stages` holds the names of the stages.
    """
    columns = {name: candidates[name] for name in candidates.dtype.names}
    columns |= {name: rejections[name] for name in rejections.dtype.names if name != "time_utc"}
    columns["time_utc_ms"] = rejections["time_utc"].astype(np.int64)
    with h5py.File(path, "w") as file:
        file.attrs["stages"] = list(stage_names)
        for name, values in columns.items():
            file.create_dataset(name, data=values, compression="gzip", shuffle=True)

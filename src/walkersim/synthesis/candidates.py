"""The constellations that a grid search tries, from the fewest satellites to the most."""

from functools import lru_cache
from itertools import pairwise

import numpy as np

from walkersim.config.synthesis import SynthesisConfig
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement

CANDIDATE_DTYPE = np.dtype(
    [
        ("index", np.int64),
        ("num_planes", np.int64),
        ("sats_per_plane", np.int64),
        ("inclination_deg", np.float64),
        ("phasing", np.float64),
        ("num_sats", np.int64),
    ]
)
"""One candidate. `index` is its place in the full grid and stays the same when candidates are left out."""


@lru_cache(maxsize=1)
def candidate_grid(config: SynthesisConfig) -> np.ndarray:
    """Return every candidate of a configuration, `[candidate]` of `CANDIDATE_DTYPE`, fewest satellites first.

    These are all combinations of planes, satellites per plane, phasing and inclination. The phasing factor
    F of a delta runs from 0 to P - 1. A star has only F = P / 2, half a satellite spacing between planes.

    Candidates with equally many satellites are ordered by number of planes, then
    phasing, then inclination. `config.min_num_sats` is not applied here.

    The grid is the same at every orbit height, so it is kept for the next one and cannot be written to.
    """
    first_planes, last_planes = config.num_planes_range
    grid = np.concatenate(
        [_candidates_with_planes(config, planes) for planes in range(first_planes, last_planes + 1)]
    )
    grid = grid[np.argsort(grid["num_sats"], kind="stable")]
    grid["index"] = np.arange(len(grid))
    grid.flags.writeable = False
    return grid


def tiers(grid: np.ndarray) -> list[slice]:
    """Return the parts of an ordered grid that have equally many satellites, fewest first."""
    _, first_rows = np.unique(grid["num_sats"], return_index=True)
    return [slice(first, end) for first, end in pairwise([*first_rows.tolist(), len(grid)])]


def design_of(config: SynthesisConfig, orbit_height_m: float, candidate: np.void) -> Design:
    """Return a candidate as a design at an orbit height. `orbits(zone_of(config))` places its satellites."""
    return Design(
        kind=config.kind,
        orbit_height_m=orbit_height_m,
        inclination_deg=float(candidate["inclination_deg"]),
        num_planes=int(candidate["num_planes"]),
        sats_per_plane=int(candidate["sats_per_plane"]),
        phasing=float(candidate["phasing"]),
    )


@lru_cache(maxsize=4)
def zone_of(config: SynthesisConfig) -> ZoneRequirement:
    """Return the region of a configuration, kept for all candidates of a search."""
    return ZoneRequirement(
        config.latitude_range_deg,
        config.min_elevation_deg,
        config.earth_frame,
        config.start_time_utc,
        config.min_satellites_in_view,
    )


def _candidates_with_planes(config: SynthesisConfig, num_planes: int) -> np.ndarray:
    """Return the candidates with `num_planes` planes; `index` is not set yet."""
    first_sats, last_sats = config.sats_per_plane_range
    sats_per_plane, phasing, inclination_deg = np.meshgrid(
        np.arange(first_sats, last_sats + 1),
        [num_planes / 2] if config.kind == "star" else np.arange(num_planes),
        config.inclination_deg.values(),
        indexing="ij",
    )
    candidates = np.zeros(sats_per_plane.size, CANDIDATE_DTYPE)
    candidates["num_planes"] = num_planes
    candidates["sats_per_plane"] = sats_per_plane.ravel()
    candidates["inclination_deg"] = inclination_deg.ravel()
    candidates["phasing"] = phasing.ravel()
    candidates["num_sats"] = num_planes * candidates["sats_per_plane"]
    return candidates

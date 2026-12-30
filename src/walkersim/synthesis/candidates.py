"""The constellations that a grid search tries, from the fewest satellites to the most."""

from itertools import pairwise

import numpy as np

from walkersim.config.synthesis import SynthesisConfig

CANDIDATE_DTYPE = np.dtype(
    [
        ("index", np.int64),
        ("num_planes", np.int64),
        ("sats_per_plane", np.int64),
        ("inclination_deg", np.float64),
        ("phasing", np.float64),
        ("total_sats", np.int64),
    ]
)
"""One candidate. `index` is its place in the full grid and stays the same when candidates are left out."""


def candidate_grid(config: SynthesisConfig) -> np.ndarray:
    """Return every candidate of a configuration, `[candidate]` of `CANDIDATE_DTYPE`, fewest satellites first.

    These are all combinations of planes, satellites per plane, phasing and inclination. The phasing factor
    F of a delta runs from 0 to P - 1. A star has only F = P / 2, half a satellite spacing between planes.

    Candidates with equally many satellites are in the order of gridsearch.m: by number of planes, then
    phasing, then inclination. `config.min_total_sats` is not applied here.
    """
    first_planes, last_planes = config.num_planes_range
    grid = np.concatenate(
        [_candidates_with_planes(config, planes) for planes in range(first_planes, last_planes + 1)]
    )
    grid = grid[np.argsort(grid["total_sats"], kind="stable")]
    grid["index"] = np.arange(len(grid))
    return grid


def tiers(grid: np.ndarray) -> list[slice]:
    """Return the parts of an ordered grid that have equally many satellites, fewest first."""
    _, first_rows = np.unique(grid["total_sats"], return_index=True)
    return [slice(first, end) for first, end in pairwise([*first_rows.tolist(), len(grid)])]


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
    candidates["total_sats"] = num_planes * candidates["sats_per_plane"]
    return candidates

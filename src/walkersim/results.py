"""What a simulation returns, and the folder on disk that keeps it.

    save_run(result, config, "runs/my_run")
    run = load_run("runs/my_run")
    run.result.link.budget.SNR_dB     # the same numbers as before

A run folder holds three files:

- `config.toml`: the configuration, which `walkersim simulate` can run again
- `result.h5`: every array of `SimulationResult`, compressed. The groups `users`, `coverage`, `service` and
  `link` mirror the classes below, so `result.link.budget.SNR_dB` is the dataset `/link/budget/SNR_dB`. The
  attribute `unit` of a dataset is its unit.
- `summary.json`: the summary numbers, and how the run was made: seed, commit, versions, times
"""

import dataclasses
import json
import math
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path
from types import NoneType, UnionType
from typing import Any, get_args, get_type_hints

import h5py
import numpy as np

from walkersim.config import SimulationConfig, load_config, save_config
from walkersim.config.backhaul import service_requirement
from walkersim.config.result_folder import SIMULATION, check_folder, content_of
from walkersim.coverage import Coverage, ServiceHistory
from walkersim.link.result_types import BeamSignals, LinkBudget, Throughput
from walkersim.link.setup import LinkSetup
from walkersim.provenance import git_state, package_versions
from walkersim.users import Users

RESULT_GROUPS = ("users", "coverage", "service", "link")

RESULT_VERSION = 3
"""Goes up when the content of a run folder, or what its numbers mean, changes. A folder of another version is
not read."""

# The unit is the end of a name. The first match counts, so an ending comes before the shorter ones in it.
UNIT_OF_ENDING = {
    "_dBW_m2_MHz": "dBW/m^2/MHz",
    "_dBm_Hz": "dBm/Hz",
    "_dBm": "dBm",
    "_dBi": "dBi",
    "_dB": "dB",
    "_bit_s": "bit/s",
    "_pct": "%",
    "_deg": "degrees",
    "_m": "m",
    "_s": "s",
    "_K": "K",
}


@dataclass(frozen=True, eq=False)
class LinkResult:
    """The downlink from the serving satellite to every user at every time, arrays `[ue, time]`."""

    setup: LinkSetup
    """Gain, power and beams of the satellites."""
    setup_is_from_config: bool
    """False if the caller of `simulate` gave its own set-up, which the configuration does not describe."""
    atmospheric_loss_dB: np.ndarray
    """Also a number where there is no link."""
    sky_temperature_K: np.ndarray
    """Also a number where there is no link."""
    signals: BeamSignals
    budget: LinkBudget
    throughput: Throughput


@dataclass(frozen=True, eq=False)
class SimulationResult:
    """Everything one simulation computed. Rows are the users in the order of `users`, columns the times."""

    users: Users
    times_s: np.ndarray
    """The time steps `[time]`, in seconds since the start time."""
    coverage: Coverage
    """Coverage of each user over the whole time, `[ue]`."""
    service: ServiceHistory | None
    """The serving satellite at every time, `[ue, time]`. None for a run that only counted satellites."""
    link: LinkResult | None
    """None for a run without a link."""
    wall_time_s: dict[str, float]
    """How long each phase of the simulation took."""
    num_threads: int
    device: str = "cpu"
    """What counted the visible satellites, see `walkersim.gpu`."""

    @cached_property
    def summary(self) -> dict[str, float]:
        """The result in a few numbers, calculated from the arrays (see `summarise`)."""
        return summarise(self.coverage, self.times_s, self.link)


@dataclass(frozen=True, eq=False)
class SavedRun:
    """A run read back from its folder."""

    config: SimulationConfig
    result: SimulationResult
    details: dict[str, Any]
    """The content of `summary.json`."""


def summarise(coverage: Coverage, times_s: np.ndarray, link: LinkResult | None) -> dict[str, float]:
    """Return the summary numbers: worst and mean values over all users and, with a link, over all times.

    `longest_gap_s` is the longest time that any user waits for the next satellite. It is the number of
    uncovered time steps in a row times the sample time, so it is accurate to plus or minus one sample time.
    The throughput statistics are over all users and times, and a user without a satellite counts with 0. The
    10th percentile is interpolated by the method that NumPy calls "hazen". The SNR, SIR and SINR statistics
    are over the values in dB, and leave out users without a satellite; NaN if nothing is left.
    """
    summary = {
        "worst_coverage_pct": coverage.worst_coverage_pct,
        "mean_coverage_pct": float(coverage.coverage_probability_pct.mean()),
        "min_visible_satellites": int(coverage.min_visible_satellites.min()),
        "mean_visible_satellites": float(coverage.mean_visible_satellites.mean()),
        "max_num_gaps": int(coverage.num_gaps.max()),
        "longest_gap_s": float(coverage.longest_gap_steps.max() * _sample_time_s(times_s)),
    }
    if link is None:
        return summary

    throughput_bit_s = link.throughput.throughput_bit_s
    summary["mean_throughput_bit_s"] = float(throughput_bit_s.mean())
    summary["percentile_10_throughput_bit_s"] = float(np.percentile(throughput_bit_s, 10, method="hazen"))
    for name in ("SNR_dB", "SIR_dB", "SINR_dB"):
        ratio_dB = getattr(link.budget, name)
        served_dB = ratio_dB[~np.isnan(ratio_dB)]
        for statistic, function in (("mean", np.mean), ("min", np.min), ("max", np.max)):
            summary[f"{statistic}_{name}"] = float(function(served_dB)) if served_dB.size else math.nan
    return summary


def _sample_time_s(times_s: np.ndarray) -> float:
    """Return the time between two steps. Only the last step can be shorter; a single step counts as 0 s."""
    return float(times_s[1] - times_s[0]) if len(times_s) > 1 else 0.0


def save_run(
    result: SimulationResult, config: SimulationConfig, folder: Path | str, overwrite: bool = False
) -> Path:
    """Write the run folder and return its path. Existing parent folders are used, missing ones made.

    A folder that already holds a run is an error, unless `overwrite`: then its three files are replaced and
    any others, such as figures, stay. A folder that holds something else is always an error.
    """
    folder = Path(folder)
    check_run_folder(folder, overwrite)
    details = {
        "result_version": RESULT_VERSION,
        "service_requirement": service_requirement(config.backhaul),
        "summary": {name: _finite_or_none(value) for name, value in result.summary.items()},
        "seed": config.users.seed_used,
        "num_ues": len(result.users),
        "num_time_steps": len(result.times_s),
        "link_setup_is_from_config": None if result.link is None else result.link.setup_is_from_config,
        "wall_time_s": result.wall_time_s,
        "num_threads": result.num_threads,
        "device": result.device,
        "num_host_cpus": os.cpu_count(),
        "git": git_state(),
        "versions": package_versions(),
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }

    folder.mkdir(parents=True, exist_ok=True)
    save_config(config, folder / "config.toml")
    with h5py.File(folder / "result.h5", "w") as file:
        _write_value(file, "times_s", result.times_s)
        for name in RESULT_GROUPS:
            _write_value(file, name, getattr(result, name))
    (folder / "summary.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
    return folder


def load_run(folder: Path | str) -> SavedRun:
    """Read a run folder. Its arrays and summary equal those that were saved."""
    folder = Path(folder)
    details = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    if details.get("result_version") != RESULT_VERSION:
        raise ValueError(
            f"{folder} was written by another version of walkersim (commit {details['git']['commit']}), "
            f"whose results are not comparable. Simulate {folder / 'config.toml'} again; its [link] table "
            "may need changes, see LinkConfig."
        )
    config = load_config(folder / "config.toml")
    group_types = get_type_hints(SimulationResult)
    with h5py.File(folder / "result.h5") as file:
        groups = {name: _read_value(file, name, group_types[name]) for name in RESULT_GROUPS}
        result = SimulationResult(
            times_s=file["times_s"][()],
            **groups,
            wall_time_s=details["wall_time_s"],
            num_threads=details["num_threads"],
            device=details.get("device", "cpu"),
        )
    return SavedRun(config, result, details)


def check_run_folder(folder: Path | str, overwrite: bool) -> None:
    """Raise FileExistsError unless a run may be written to the folder, see `save_run`."""
    check_folder(folder, SIMULATION)
    if not overwrite and content_of(folder) == SIMULATION:
        raise FileExistsError(
            f"{folder} already holds a run. Add --overwrite to replace it, or --output DIR to write to "
            "another folder"
        )


def _write_value(parent: h5py.Group, name: str, value: Any) -> None:
    """Write a dataclass as a group, an array or a number as a dataset with its unit, and None not at all."""
    if value is None:
        return
    if dataclasses.is_dataclass(value):
        group = parent.create_group(name)
        for field in dataclasses.fields(value):
            _write_value(group, field.name, getattr(value, field.name))
        return
    # HDF5 cannot compress a single number or an empty array. The lowest level is nearly as good as the
    # highest and four times faster.
    compression = (
        {"compression": "gzip", "compression_opts": 1, "shuffle": True} if np.size(value) > 1 else {}
    )
    dataset = parent.create_dataset(name, data=value, **compression)
    dataset.attrs["unit"] = next((unit for end, unit in UNIT_OF_ENDING.items() if name.endswith(end)), "1")


def _read_value(parent: h5py.Group, name: str, expected_type: Any) -> Any:
    """Read what `_write_value` wrote for a dataclass field of the type `expected_type`."""
    if name not in parent:
        return None
    if isinstance(parent[name], h5py.Group):
        if isinstance(expected_type, UnionType):  # "X | None"; the group exists, so the value is an X
            (expected_type,) = (option for option in get_args(expected_type) if option is not NoneType)
        fields = get_type_hints(expected_type).items()
        return expected_type(**{field: _read_value(parent[name], field, type_) for field, type_ in fields})
    value = parent[name][()]
    return value if isinstance(value, np.ndarray) else value.item()


def _finite_or_none(value: float) -> float | None:
    """Return None for NaN and infinity, which JSON does not have."""
    return value if math.isfinite(value) else None

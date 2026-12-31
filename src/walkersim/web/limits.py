"""What a stranger may ask of this server, and the sentence that says why not.

A configuration goes through three checks:

1. `_check_size_and_counts`, before the package's loader reads it. The loader makes a list as long as
   `count` says, so a count of a million million would fill the memory of the server itself.
2. The package's own loader, which refuses unknown keys and implausible values.
3. `_check_files` and `_check_work`: no file on the server, and no more work than the settings allow.

What a job costs beyond the estimate is caught while it runs (worker.py): time, memory and file size.
"""

import tomllib
from dataclasses import dataclass
from typing import Any

from walkersim.config import SimulationConfig, SynthesisConfig
from walkersim.config.toml_files import config_from_table
from walkersim.web.configuration_text import as_text
from walkersim.web.settings import ServerSettings


class Refusal(ValueError):
    """What was asked is not done. The message is for the visitor: what is wrong and what to change."""


class TooBusy(Refusal):
    """What was asked is fine, but not now."""


LARGEST_COUNTS = {
    "count": 10_000,
    "num_planes": 5_000,
    "sats_per_plane": 5_000,
    "num_planes_range": 5_000,
    "sats_per_plane_range": 5_000,
    "min_num_sats": 1_000_000,
    "target_num_candidates": 100_000,
    "num_start_times": 100,
    "num_ues": 10_000_000,
    "seed": 2**63,
    "frequency_reuse_factor": 1_000,
    "max_num_hops": 10_000,
}
"""Whole numbers over which the package loops, or which it cannot hold if they are larger. These bounds only
protect the loader; the limits that a visitor meets are in settings.py."""

SETTINGS_THAT_NAME_A_FILE = {
    "population_file": 'choose another kind of users, for example kind = "spiral" with num_ues = 500',
    "P618_table_file": "set use_P618 = false and give fixed_atmospheric_loss_dB, or leave the file out: the "
    "server has tables for 13.5 and 20 GHz",
}


@dataclass(frozen=True)
class CheckedConfiguration:
    """A configuration that this server accepts."""

    config: SynthesisConfig | SimulationConfig
    text: str
    """The configuration as the loader understood it, written again. What the visitor typed is not kept."""
    work: float
    """How much there is to do, to compare jobs with each other: designs times orbit heights for a search,
    users times time steps times satellites for a simulation."""


def check_configuration(text: str, settings: ServerSettings) -> CheckedConfiguration:
    """Return the configuration in `text`, or raise a `Refusal`."""
    if len(text.encode("utf-8", "replace")) > settings.max_text_bytes:
        raise Refusal(f"The configuration is longer than {settings.max_text_bytes} bytes.")
    try:
        table = tomllib.loads(text)
        _check_size_and_counts(table)
        config = config_from_table(table)
        _check_files(config)
        work = _check_work(config, settings)
        return CheckedConfiguration(config, as_text(config), work)
    except Refusal:
        raise
    except ValueError as error:  # the loader's own sentences
        raise Refusal(str(error)) from error
    except (ArithmeticError, TypeError, RecursionError, MemoryError) as error:
        raise Refusal(
            "The configuration cannot be used: a number in it is far too large or too small, or it is nested "
            "too deeply."
        ) from error


def _check_size_and_counts(value: Any, key: str = "") -> None:
    """Refuse a whole number above its bound in `LARGEST_COUNTS`, wherever it stands."""
    if isinstance(value, dict):
        for inner_key, inner_value in value.items():
            _check_size_and_counts(inner_value, inner_key)
    elif isinstance(value, list):
        for item in value:
            _check_size_and_counts(item, key)
    elif isinstance(value, int) and abs(value) > LARGEST_COUNTS.get(key, abs(value)):
        raise Refusal(f"{key} is {_shortened(value)}. The most that can be read is {LARGEST_COUNTS[key]:,}.")


def _shortened(value: int) -> str:
    return f"{value:,}" if abs(value) < 10**15 else "an enormous number"


def _check_files(config: SynthesisConfig | SimulationConfig) -> None:
    """Refuse a setting that names a file, whether there is one or not."""
    if isinstance(config, SynthesisConfig):
        return
    for part in (config.users, config.link):
        for setting, instead in SETTINGS_THAT_NAME_A_FILE.items():
            if getattr(part, setting, None) is not None:
                raise Refusal(f"{setting} names a file, and this server opens none for visitors: {instead}.")


def _check_work(config: SynthesisConfig | SimulationConfig, settings: ServerSettings) -> float:
    """Return how much work a configuration is, or refuse it."""
    if isinstance(config, SynthesisConfig):
        return _check_search(config, settings)
    num_steps = config.duration_s // config.sample_time_s + 1
    num_users = config.users.num_ues or 0
    num_sats = config.constellation.num_sats
    _check_limit(num_sats, settings.max_satellites, "satellites", "Use fewer planes or satellites per plane")
    _check_users_and_steps(num_users, num_steps, settings)
    work = num_users * num_steps * num_sats
    _check_limit(
        work,
        settings.max_simulation_work,
        "users times time steps times satellites",
        "Use fewer users (num_ues), a shorter duration_s or a longer sample_time_s",
    )
    return work


def _check_search(config: SynthesisConfig, settings: ServerSettings) -> float:
    num_heights = len(set(config.orbit_height_values_km()))
    num_designs = num_designs_per_height(config)
    _check_limit(num_heights, settings.max_orbit_heights, "orbit heights", "Search fewer")
    _check_limit(
        config.num_planes_range[1] * config.sats_per_plane_range[1],
        settings.max_satellites,
        "satellites in the largest design",
        "Lower the end of num_planes_range or sats_per_plane_range",
    )
    fewer = "Narrow num_planes_range or sats_per_plane_range, or lower the count of inclination_deg"
    _check_limit(num_designs, settings.max_designs_per_height, "designs at each orbit height", fewer)
    work = num_heights * num_designs
    _check_limit(work, settings.max_designs, "designs over all orbit heights", f"{fewer} or of the heights")
    if config.verification == "sampled":
        for stage in config.stages():
            _check_users_and_steps(stage.num_ues, stage.duration_s // config.sample_time_s + 1, settings)
    return work


def num_designs_per_height(config: SynthesisConfig) -> int:
    """Return how many rows `candidate_grid` makes. A Delta with P planes has P phasings, a Star one."""
    first, last = config.num_planes_range
    num_layouts = last - first + 1
    if config.kind == "delta":
        num_layouts = (first + last) * num_layouts // 2
    fewest, most = config.sats_per_plane_range
    return num_layouts * (most - fewest + 1) * config.inclination_deg.count


def _check_users_and_steps(num_users: float, num_steps: float, settings: ServerSettings) -> None:
    _check_limit(
        num_users * num_steps,
        settings.max_users_times_steps,
        "users times time steps",
        "Use fewer users, a shorter duration_s or a longer sample_time_s",
    )


def _check_limit(size: float, limit: float, what: str, advice: str) -> None:
    if size > limit:
        raise Refusal(f"This is {size:,.0f} {what}. This server takes at most {limit:,.0f}. {advice}.")

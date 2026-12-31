"""What a stranger may ask of this server, and the sentence that says why not.

A configuration goes through three checks:

1. `_check_numbers`, before anything is made from it: every number is finite, and a count is no larger than
   what this server is ready to hold. So nobody can make it build a list of a million million values.
2. The package's own loader, which refuses unknown keys and implausible values.
3. `_check_files` and `_check_work`: no file on the server, and no more work than the settings allow.

A number that comes alone, from a field of a form or of a script's request, goes through `checked_number`.

What a job costs beyond the estimate is caught while it runs (worker.py): time, memory and file size.
"""

import math
import tomllib
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from walkersim.config import BackhaulConfig, SimulationConfig, SmallestSearchConfig, SynthesisConfig
from walkersim.config.toml_files import config_from_table
from walkersim.plotting.plain_words import TERMS
from walkersim.web.configuration_text import as_text
from walkersim.web.search_cost import expected_work
from walkersim.web.settings import ServerSettings


class Refusal(ValueError):
    """What was asked is not done. The message is for the visitor: what is wrong and what to change."""


class TooBusy(Refusal):
    """What was asked is fine, but not now."""


WORDS_OF_THE_TEXT = {
    "heights": ("orbit heights", "Search fewer"),
    "satellites": (
        "satellites in the largest design",
        "Lower the end of num_planes_range or sats_per_plane_range",
    ),
    "designs": (
        "designs at each orbit height",
        "Narrow num_planes_range or sats_per_plane_range, or lower the count of inclination_deg",
    ),
    "work": (
        "layouts that would probably have to be tried, large ones counted several times",
        "Search fewer orbit heights or greater ones, a narrower latitude_range_deg, a lower "
        "min_elevation_deg, a lower min_satellites_in_view or fewer inclinations",
    ),
}
"""What a refusal calls each limit of a search, and what it advises, to somebody who wrote a configuration."""
WORDS_OF_THE_FORM = {
    "heights": (f"{TERMS.orbit_height}s", "Choose fewer"),
    "satellites": (
        f"satellites, with the most {TERMS.orbital_plane}s and the most satellites in each",
        f"Allow fewer {TERMS.plane}s, or fewer satellites in a {TERMS.plane}",
    ),
    "designs": (
        f"{TERMS.constellation}s to try at each {TERMS.orbit_height}",
        f"Allow fewer {TERMS.plane}s or fewer satellites in a {TERMS.plane}, or try fewer "
        f"{TERMS.inclination}s",
    ),
    "work": (
        f"{TERMS.constellation}s that would probably have to be tried, large ones counted several times",
        f"Choose greater {TERMS.orbit_height}s or fewer of them, a narrower {TERMS.latitude_band}, a "
        f"smaller {TERMS.minimum_elevation}, or fewer satellites {TERMS.in_view} at once",
    ),
}
"""The same to somebody who answered the questions of the first page."""

LARGEST_NUMBER = 1e15
"""No quantity in a configuration comes near this: the largest are frequencies, about 1e11 Hz."""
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
protect the server itself; the limits that a visitor meets are in settings.py."""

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
    """How much there is to do, to compare jobs with each other: the designs that a search has to try
    (search_cost.py), comparisons of a satellite with something else (`_simulation_work`) for a simulation."""


def checked_number(
    value: object, name: str, lowest: float, highest: float, *, is_whole: bool = False
) -> float | int:
    """Return what a visitor gave as a number from `lowest` to `highest`, or raise a `Refusal` with its name.

    A decimal comma is accepted. What passes is finite.
    """
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        number = math.nan
    if not math.isfinite(number):
        raise Refusal(f"{name} must be a number.")
    if is_whole and not number.is_integer():
        raise Refusal(f"{name} must be a whole number.")
    if not lowest <= number <= highest:
        raise Refusal(f"{name} must be between {lowest:,} and {highest:,}.")
    return int(number) if is_whole else number


@contextmanager
def mistakes_refused() -> Iterator[None]:
    """Turn what the package says about an impossible configuration into a `Refusal`."""
    try:
        yield
    except Refusal:
        raise
    except ValueError as error:  # the package's own sentences
        raise Refusal(str(error)) from error
    except (ArithmeticError, TypeError, RecursionError, MemoryError) as error:
        raise Refusal(
            "The configuration cannot be used: a number in it is far too large or too small, or it is nested "
            "too deeply."
        ) from error


def check_configuration(
    text: str, settings: ServerSettings, words: Mapping[str, tuple[str, str]] = WORDS_OF_THE_TEXT
) -> CheckedConfiguration:
    """Return the configuration in `text`, or raise a `Refusal`, which speaks of the limits in `words`."""
    try:
        num_bytes = len(text.encode("utf-8"))
    except UnicodeEncodeError as error:  # half of a character, which JSON can hold and nothing else
        raise Refusal("The configuration has a character that cannot be written to a file.") from error
    if num_bytes > settings.max_text_bytes:
        raise Refusal(f"The configuration is longer than {settings.max_text_bytes} bytes.")
    with mistakes_refused():
        table = tomllib.loads(text)
        _check_numbers(table)
        config = config_from_table(table)
        if isinstance(config, SmallestSearchConfig):
            raise Refusal(
                'This website cannot run task = "find_smallest" yet. Use the questions of the first page, or '
                "walkersim synthesize numerical on your own computer."
            )
        _check_files(config)
        work = _check_work(config, settings, words)
        return CheckedConfiguration(config, as_text(config), work)


def _check_numbers(value: Any, key: str = "") -> None:
    """Refuse a number that is not finite or above its bound, wherever it stands in a table."""
    if isinstance(value, dict):
        for inner_key, inner_value in value.items():
            _check_numbers(inner_value, inner_key)
    elif isinstance(value, list):
        for item in value:
            _check_numbers(item, key)
    elif isinstance(value, int | float):
        if isinstance(value, float) and not math.isfinite(value):
            raise Refusal(f"{key} is {value}, which is no number to calculate with.")
        largest = LARGEST_COUNTS.get(key, LARGEST_NUMBER)
        if abs(value) > largest:
            raise Refusal(f"{key} is {_shortened(value)}. The most that can be read is {largest:,.0f}.")


def _shortened(value: float) -> str:
    return f"{value:,}" if abs(value) < 10**15 else "an enormous number"


def _check_files(config: SynthesisConfig | SimulationConfig) -> None:
    """Refuse a setting that names a file, whether there is one or not."""
    if isinstance(config, SynthesisConfig):
        return
    for part in (config.users, config.link):
        for setting, instead in SETTINGS_THAT_NAME_A_FILE.items():
            if getattr(part, setting, None) is not None:
                raise Refusal(f"{setting} names a file, and this server opens none for visitors: {instead}.")


def _check_work(
    config: SynthesisConfig | SimulationConfig,
    settings: ServerSettings,
    words: Mapping[str, tuple[str, str]],
) -> float:
    """Return how much work a configuration is, or refuse it."""
    if isinstance(config, SynthesisConfig):
        return _check_search(config, settings, words)
    num_steps = config.duration_s // config.sample_time_s + 1
    num_users = config.users.num_ues or 0
    num_sats = config.constellation.num_sats
    _check_limit(num_sats, settings.max_satellites, "satellites", "Use fewer planes or satellites per plane")
    _check_users_and_steps(num_users, num_steps, settings)
    orbit = config.constellation
    compared_with = num_users + _num_backhaul_partners(
        config.backhaul, orbit.kind, orbit.num_planes, orbit.sats_per_plane
    )
    return _simulation_work(num_steps, num_sats, compared_with, settings)


def _simulation_work(
    num_steps: float, num_sats: int, compared_with: float, settings: ServerSettings
) -> float:
    """Return how often a satellite is compared with something else, or refuse it."""
    work = num_steps * num_sats * compared_with
    _check_limit(
        work,
        settings.max_simulation_work,
        "time steps times satellites times what each is compared with (users, ground stations, linked "
        "satellites)",
        "Use fewer users (num_ues), a shorter duration_s, a longer sample_time_s or a simpler topology",
    )
    return work


def _num_backhaul_partners(
    backhaul: BackhaulConfig | None, kind: str, num_planes: int, sats_per_plane: int
) -> float:
    """Return the ground stations and, on average, the satellites with which each satellite is compared to
    find its way to the ground (`walkersim.backhaul.possible_links`; each pair counts once)."""
    if backhaul is None:
        return 0
    num_stations, links = len(backhaul.ground_stations), backhaul.inter_satellite_links
    if links is None:
        return num_stations
    if links.topology == "all_in_view":
        return num_stations + num_planes * sats_per_plane / 2
    across_seam = sats_per_plane / num_planes if links.topology == "grid_and_seam" and kind == "star" else 0
    return num_stations + 2 + across_seam


def _check_search(
    config: SynthesisConfig, settings: ServerSettings, words: Mapping[str, tuple[str, str]]
) -> float:
    num_heights = len(set(config.orbit_height_values_km()))
    num_sats = config.num_planes_range[1] * config.sats_per_plane_range[1]
    _check_limit(num_heights, settings.max_orbit_heights, *words["heights"])
    _check_limit(num_sats, settings.max_satellites, *words["satellites"])
    _check_limit(num_designs_per_height(config), settings.max_designs_per_height, *words["designs"])
    work = expected_work(config)
    _check_limit(work, settings.max_search_work, *words["work"])
    if config.verification == "sampled":
        num_planes, sats_per_plane = config.num_planes_range[1], config.sats_per_plane_range[1]
        partners = _num_backhaul_partners(config.backhaul, config.kind, num_planes, sats_per_plane)
        for stage in config.stages():
            num_steps = stage.duration_s // config.sample_time_s + 1
            _check_users_and_steps(stage.num_ues, num_steps, settings)
            _simulation_work(num_steps, num_planes * sats_per_plane, partners, settings)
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

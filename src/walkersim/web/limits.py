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
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from walkersim.config import BackhaulConfig, BestElevationConfig, SimulationConfig, SynthesisConfig
from walkersim.config.smallest_search import LARGEST_NUM_SATS, ZoneSearchConfig
from walkersim.config.toml_files import config_from_table
from walkersim.plotting.plain_words import TERMS
from walkersim.web.configuration_text import AnyConfig, as_text
from walkersim.web.plane_limit import most_satellites, will_finish, with_limit_if_needed
from walkersim.web.search_cost import expected_seconds, num_designs_per_height
from walkersim.web.settings import ServerSettings


class Refusal(ValueError):
    """What was asked is not done. The message is for the visitor: what is wrong and what to change."""


class TooBusy(Refusal):
    """What was asked is fine, but not now."""


TOO_LONG_TEXT = (
    "Search fewer orbit heights or greater ones, a narrower latitude_range_deg, a lower min_elevation_deg or "
    "a lower min_satellites_in_view"
)
"""What to change in a search that would take too long, for somebody who wrote a configuration."""
TOO_LONG_FORM = (
    f"Choose greater {TERMS.orbit_height}s or fewer of them, a narrower {TERMS.latitude_band}, a smaller "
    f"{TERMS.minimum_elevation}, or fewer satellites {TERMS.in_view} at once"
)
"""The same for somebody who answered the questions of the first page."""
FEWER_SATELLITES = {
    TOO_LONG_TEXT: "Use fewer satellites (num_sats), search fewer orbit heights, or lower max_num_planes",
    TOO_LONG_FORM: f"Choose fewer satellites, fewer {TERMS.orbit_height}s or fewer {TERMS.orbital_plane}s",
}
"""What to change in place of these if the number of satellites is given, and so decides how long it takes."""

LARGEST_NUMBER = 1e15
"""No quantity in a configuration comes near this: the largest are frequencies, about 1e11 Hz."""
LARGEST_COUNTS = {
    "count": 10_000,
    "num_planes": 5_000,
    "max_num_planes": 5_000,
    "max_num_sats": 1_000_000,
    "sats_per_plane": 5_000,
    "num_planes_range": 5_000,
    "sats_per_plane_range": 5_000,
    "num_sats": LARGEST_NUM_SATS,
    "min_num_sats": 1_000_000,
    "target_num_candidates": 100_000,
    "num_start_times": 100,
    "num_confirming_start_times": 27,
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

    config: AnyConfig
    text: str
    """The configuration as the loader understood it, written again. What the visitor typed is not kept."""
    work: float
    """How much there is to do, to compare jobs with each other: the seconds that a search will probably take
    (search_cost.py), comparisons of a satellite with something else (`_simulation_work`) for a simulation."""
    has_plane_limit_of_site: bool = False
    """Whether this website had to set a limit of orbital planes, which is then in the configuration."""
    is_too_long_to_finish: bool = False
    """Whether the search will probably be stopped when its time is over, and show what is proven by then."""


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
    text: str, settings: ServerSettings, advice: str = TOO_LONG_TEXT
) -> CheckedConfiguration:
    """Return the configuration in `text`, or raise a `Refusal`. `advice` is what to change in a search that
    would take too long."""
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
        if isinstance(config, ZoneSearchConfig):
            return _check_zone_search(config, settings, advice)
        _check_files(config)
        work = _check_work(config, settings, advice)
        return CheckedConfiguration(config, as_text(config), work)


def _check_zone_search(
    config: ZoneSearchConfig, settings: ServerSettings, advice: str
) -> CheckedConfiguration:
    """Return a search without a grid, with a limit of orbital planes if it would not finish without."""
    _check_num_heights(config, settings)
    if isinstance(config, BestElevationConfig):
        _check_num_sats(config, settings)
        advice = FEWER_SATELLITES[advice]
    searched = with_limit_if_needed(config, settings)
    if getattr(searched, "test_with_sgp4", False) and not will_finish(searched, settings):
        # The test comes after the proof, so a search that is stopped says nothing of SGP4.
        raise Refusal(
            f"With the test with {TERMS.sgp4}, this search would probably take "
            f"{_minutes_in_words(expected_seconds(searched))}, {NOT_SURE}. {advice}. Or search with perfect "
            "circles only."
        )
    seconds = _check_time(searched, settings.max_expected_minutes, TOO_LONG, settings.search_minutes, advice)
    return CheckedConfiguration(
        searched, as_text(searched), seconds, searched != config, not will_finish(searched, settings)
    )


def _check_num_sats(config: BestElevationConfig, settings: ServerSettings) -> None:
    """Refuse more satellites than the search for their highest elevation can go through."""
    _check_limit(config.num_sats, settings.max_satellites, "satellites", "Lower the number")
    most = most_satellites(config, settings)
    if config.num_sats > most:
        planes = f" in up to {config.max_num_planes} {TERMS.plane}s" if config.max_num_planes else ""
        raise Refusal(
            f"For this {TERMS.latitude_band}, this website has the time to find out how good up to about "
            f"{most} satellites{planes} are, and not {config.num_sats:,}. Choose fewer satellites."
        )


def _check_num_heights(config: SynthesisConfig | ZoneSearchConfig, settings: ServerSettings) -> None:
    num_heights = len(set(config.orbit_height_values_km()))
    _check_limit(num_heights, settings.max_orbit_heights, f"{TERMS.orbit_height}s", "Search fewer")


TOO_LONG, NOT_SURE = "too long for this website", "too long to be sure of an answer"
"""Why a search is refused: one that shows what it has when it is stopped, and one that then shows nothing."""


def _check_time(
    config: SynthesisConfig | ZoneSearchConfig,
    max_minutes: float,
    why: str,
    stopped_after_minutes: float,
    advice: str,
) -> float:
    """Return how many seconds a search will probably take, or refuse it if that is more than `max_minutes`,
    and say `why`. The time that the visitor reads is the one after which such a search is stopped."""
    seconds = expected_seconds(config)
    if seconds > 60 * max_minutes:
        raise Refusal(
            f"This search would probably take {_minutes_in_words(seconds)}, {why}: it would be "
            f"stopped after {stopped_after_minutes:g} minutes. {advice}."
        )
    return seconds


def _minutes_in_words(seconds: float) -> str:
    """Return a time that is only roughly known, also one that nobody would wait for."""
    return f"about {seconds / 60:,.0f} minutes" if seconds < 86_400 else "days"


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


def _check_work(config: SynthesisConfig | SimulationConfig, settings: ServerSettings, advice: str) -> float:
    """Return how much work a grid search or a simulation is, or refuse it."""
    if isinstance(config, SynthesisConfig):
        return _check_grid_search(config, settings, advice)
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


def _check_grid_search(config: SynthesisConfig, settings: ServerSettings, advice: str) -> float:
    num_sats = config.num_planes_range[1] * config.sats_per_plane_range[1]
    _check_num_heights(config, settings)
    _check_limit(
        num_sats,
        settings.max_satellites,
        "satellites in the largest design",
        "Lower the end of num_planes_range or sats_per_plane_range",
    )
    _check_limit(
        num_designs_per_height(config),
        settings.max_designs_per_height,
        "designs at each orbit height",
        "Narrow num_planes_range or sats_per_plane_range, or lower the count of inclination_deg",
    )
    # It says nothing when it is stopped, so it is taken only if it will finish.
    seconds = _check_time(config, settings.minutes_to_finish, NOT_SURE, settings.max_minutes, advice)
    if config.verification == "sampled":
        num_planes, sats_per_plane = config.num_planes_range[1], config.sats_per_plane_range[1]
        partners = _num_backhaul_partners(config.backhaul, config.kind, num_planes, sats_per_plane)
        for stage in config.stages():
            num_steps = stage.duration_s // config.sample_time_s + 1
            _check_users_and_steps(stage.num_ues, num_steps, settings)
            _simulation_work(num_steps, num_planes * sats_per_plane, partners, settings)
    return seconds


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

"""The tables about satellites that nobody pushes: what drag alone does, next to the Sun.

Two groups. "Flock 4Q" are imaging satellites, all alike and without an engine, released together. "Starlink,
not pushed" are satellites of several shells that fell without ever rising, while above 500 km. Why nobody
pushes them, the data does not say.
"""

from dataclasses import replace

import numpy as np

from walkersim.orbit_history.csv_table import Row
from walkersim.orbit_history.daily import DailyElements
from walkersim.orbit_history.element_sets import date_text
from walkersim.orbit_history.height_loss import daily_loss_m, fit_to_sun, is_left_alone, shared_loss
from walkersim.orbit_history.in_step import moved_since_deg, percentiles_by_day, places_deg
from walkersim.orbit_history.solar_activity import SolarActivity

RELEASED_TOGETHER_HEIGHT_m = (504e3, 509e3)
"""Where the group Flock 4Q was on the first day; older and newer Flock satellites were elsewhere."""
MOST_LOSS_m_per_day = 1000.0
"""More than this over a week, above 500 km, is an engine and not drag."""
STARLINK_ABOVE_m = 500e3
DAYS_TO_SHARE = 90
"""The common loss is taken over the first 90 days: later the satellites are too far apart in height."""
LEAST_SHARE_OF_GROUP = 0.8


def left_alone_rows(
    without_engine: DailyElements, starlink: DailyElements, sun: SolarActivity, first_day: int
) -> tuple[list[Row], list[Row]]:
    """Return a row per group and day, and a row per group."""
    first_height_m = without_engine.orbit_height_m[first_day]
    low_m, high_m = RELEASED_TOGETHER_HEIGHT_m
    together = without_engine.of_satellites((first_height_m > low_m) & (first_height_m < high_m))
    with np.errstate(invalid="ignore"):
        is_high = starlink.orbit_height_m >= STARLINK_ABOVE_m
    starlink = replace(starlink, orbit_height_m=np.where(is_high, starlink.orbit_height_m, np.nan))
    groups = {"Flock 4Q": together, "Starlink, not pushed": starlink}

    day_rows, group_rows = [], []
    for name, daily in groups.items():
        alone = daily.of_satellites(is_left_alone(daily.orbit_height_m, MOST_LOSS_m_per_day))
        day_rows += _day_rows(name, alone, sun, first_day)
        group_rows.append(_group_row(name, alone, sun, first_day))
    return day_rows, group_rows


def _day_rows(name: str, alone: DailyElements, sun: SolarActivity, first_day: int) -> list[Row]:
    loss = percentiles_by_day(daily_loss_m(alone.orbit_height_m), (5, 50, 95)).round(1)
    height_km = (percentiles_by_day(alone.orbit_height_m, (50,))[:, 0] / 1000).round(2)
    moved = np.abs(moved_since_deg(places_deg(alone.argument_of_latitude_deg), first_day))
    moved = percentiles_by_day(moved, (50, 95)).round(2)
    num_sats = np.isfinite(daily_loss_m(alone.orbit_height_m)).sum(axis=1)
    return [
        {
            "group": name,
            "date": date_text(day),
            "num_sats": int(num_sats[index]),
            "height_km_median": height_km[index],
            "loss_m_p5": loss[index, 0],
            "loss_m_median": loss[index, 1],
            "loss_m_p95": loss[index, 2],
            "moved_median_deg": moved[index, 0],
            "moved_p95_deg": moved[index, 1],
            "F10.7": sun.f107_sfu[index],
            "Ap": sun.ap[index],
        }
        for index, day in enumerate(sun.day)
        if num_sats[index]
    ]


def _group_row(name: str, alone: DailyElements, sun: SolarActivity, first_day: int) -> Row:
    """Return what the satellites of a group have in common."""
    loss_m = daily_loss_m(alone.orbit_height_m)
    days = slice(first_day, first_day + DAYS_TO_SHARE)
    shared = shared_loss(loss_m[days])
    height_m = percentiles_by_day(alone.orbit_height_m[:-1], (50,))[:, 0]
    # A group that has lost many of its members is another group, with another middle loss.
    is_complete = np.isfinite(loss_m).sum(axis=1) >= LEAST_SHARE_OF_GROUP * loss_m.shape[1]
    all_year_m = percentiles_by_day(loss_m, (50,))[:, 0]
    fit = fit_to_sun(
        all_year_m[is_complete], height_m[is_complete], sun.f107_sfu[is_complete], sun.ap[is_complete]
    )
    rate = np.percentile(shared.relative_rate, (0, 5, 50, 95, 100)).round(3)
    return {
        "group": name,
        "num_sats": len(shared.relative_rate),
        "days": DAYS_TO_SHARE,
        **dict(zip(("rate_min", "rate_p5", "rate_median", "rate_p95", "rate_max"), rate, strict=True)),
        "explained_by_common_median": round(float(np.median(shared.explained)), 3),
        "days_of_fit_to_sun": int(is_complete.sum()),
        "factor_per_100_F10.7": round(fit.per_100_f107, 2),
        "factor_per_100_Ap": round(fit.per_100_ap, 2),
        "factor_per_10_km_lower": round(fit.per_10_km_lower, 2),
        "explained_by_sun_and_height": round(fit.explained, 2),
    }

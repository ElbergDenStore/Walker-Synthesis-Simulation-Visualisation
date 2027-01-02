"""What air drag takes from the height, and how often satellites rise and fall against their shell.

A satellite that is held in its shell shows little of the drag, because it is pushed up again. Drag itself
shows in satellites that are left alone: those without an engine, and those that have failed. `is_left_alone`
finds them by what they do: **they never gain height**. That does not tell drag from an engine that lowers the
satellite steadily. What does is the Sun: a loss that follows solar activity and doubles in a storm is drag.
"""

from dataclasses import dataclass

import numpy as np

from walkersim.orbit_history.in_step import percentiles_by_day

CLEAR_CHANGE_m = 20.0
"""A change of height within a day, against the middle satellite of the shell, that is counted."""
DAYS_TO_COMPARE = 7
LEAST_DAYS = 30


def daily_loss_m(orbit_height_m: np.ndarray) -> np.ndarray:
    """Return how much height each satellite loses from one midnight to the next, `[day - 1, satellite]`."""
    return orbit_height_m[:-1] - orbit_height_m[1:]


def is_left_alone(orbit_height_m: np.ndarray, most_loss_m_per_day: float) -> np.ndarray:
    """Return which satellites nobody pushes, `[satellite]`.

    A week later each of them is lower, whichever day one begins with, and by no more than
    `most_loss_m_per_day`: a satellite that is brought down with its engine loses kilometres per day.
    Satellites that are known for fewer than 30 such weeks are left out.
    """
    lost_m = orbit_height_m[:-DAYS_TO_COMPARE] - orbit_height_m[DAYS_TO_COMPARE:]
    is_known = np.isfinite(lost_m)
    is_falling = ~is_known | ((lost_m > 0) & (lost_m < most_loss_m_per_day * DAYS_TO_COMPARE))
    return is_falling.all(axis=0) & (is_known.sum(axis=0) >= LEAST_DAYS)


@dataclass(frozen=True)
class DaysBetween:
    """How many days pass between clear changes of height of a satellite, averaged over all satellites;
    infinite if there are none."""

    rises: float
    falls: float


def days_between_changes(orbit_height_m: np.ndarray) -> DaysBetween:
    """Count the days on which satellites rose, or fell, by more than 20 m against the middle one of all.

    Against the middle one, because the published heights of a whole shell rise and fall together by some 15 m
    from day to day. What is left is not yet a count of pushes. Satellites that drag lowers and an engine
    lifts now and then rise clearly and hardly ever fall clearly. Where both are as frequent, they are moved
    in both directions, or the heights of single days are that uncertain, and how often they are pushed cannot
    be told.
    """
    change_m = -daily_loss_m(orbit_height_m)
    change_m = change_m - percentiles_by_day(change_m, (50,))
    num_days = np.isfinite(change_m).sum()
    rises, falls = (change_m > CLEAR_CHANGE_m).sum(), (change_m < -CLEAR_CHANGE_m).sum()
    return DaysBetween(
        float(num_days / rises) if rises else np.inf, float(num_days / falls) if falls else np.inf
    )


@dataclass(frozen=True)
class SharedLoss:
    """How much of the loss of height is the same for all satellites of a group."""

    common_m: np.ndarray
    """The middle loss of each day, `[day]`."""
    relative_rate: np.ndarray
    """Loss of each satellite over all days, divided by what the middle one of each day adds up to,
    `[satellite]`."""
    explained: np.ndarray
    """Share of the day-to-day variation of each satellite's loss that the common loss explains: 1 is all, 0
    none. It is a little below 0 if taking the common loss away leaves more variation than there was."""


def shared_loss(loss_m: np.ndarray) -> SharedLoss:
    """Split the daily losses `[day, satellite]` of satellites at about the same height into common and
    own."""
    common_m = percentiles_by_day(loss_m, (50,))[:, 0]
    relative_rate, explained = [], []
    for own_m in loss_m.T:
        is_known = np.isfinite(own_m) & np.isfinite(common_m)
        rate = own_m[is_known].sum() / common_m[is_known].sum()
        rest = own_m[is_known] - rate * common_m[is_known]
        relative_rate.append(rate)
        explained.append(1 - rest.var() / own_m[is_known].var())
    return SharedLoss(common_m, np.array(relative_rate), np.array(explained))


@dataclass(frozen=True)
class SunFit:
    """A fit ln(loss) = constant + height, F10.7 and Ap, each with a factor."""

    per_100_f107: float
    """By what factor the loss grows if F10.7 is higher by 100."""
    per_100_ap: float
    """By what factor it grows if Ap is higher by 100."""
    per_10_km_lower: float
    """By what factor it grows if the satellites are 10 km lower."""
    explained: float
    """Share of the variation of ln(loss) that the three explain, 0 to 1."""


def fit_to_sun(
    loss_m: np.ndarray, orbit_height_m: np.ndarray, f107_sfu: np.ndarray, ap: np.ndarray
) -> SunFit:
    """Fit the loss of a group against the Sun, all arrays `[day]`; days without a loss are left out.

    Least squares. F10.7 and Ap are those of the same day; the air also answers to the days before, which is
    left out, so this shows that the Sun explains the loss and is no model to predict it with.
    """
    is_known = loss_m > 0
    columns = np.column_stack([np.ones(len(loss_m)), f107_sfu / 100, ap / 100, -orbit_height_m / 10e3])[
        is_known
    ]
    log_loss = np.log(loss_m[is_known])
    factors = np.linalg.lstsq(columns, log_loss, rcond=None)[0]
    rest = log_loss - columns @ factors
    return SunFit(*np.exp(factors[1:]).tolist(), explained=float(1 - rest.var() / log_loss.var()))

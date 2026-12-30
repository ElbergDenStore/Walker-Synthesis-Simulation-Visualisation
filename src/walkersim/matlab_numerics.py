"""Rounding and evenly spaced values as MATLAB makes them, where a result depends on the last bit."""

import math

import numpy as np


def round_half_up(value: float) -> int:
    """Round a positive number to the nearest integer, with 2.5 giving 3 (Python's `round` gives 2)."""
    return math.floor(value + 0.5)


def linspace(first: float, last: float, count: int) -> np.ndarray:
    """Return `count` evenly spaced values from `first` to `last`, equal to MATLAB's `linspace` to the bit.

    It differs from `np.linspace` in three ways. It multiplies before it divides. A single value is `last`,
    not `first`. Between -x and x the values are exactly symmetric about 0, so that a southern row of users
    weighs the same as its mirror image in the north.
    """
    if count == 1:
        return np.array([float(last)])
    steps = np.arange(count)
    num_steps = count - 1
    if first == -last:
        values = (2 * steps - num_steps) * (last / num_steps)
    else:
        values = first + steps * (last - first) / num_steps
    values[[0, -1]] = first, last
    return values

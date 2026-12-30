"""Rounding to a whole number the way MATLAB does it."""

import math


def round_half_up(value: float) -> int:
    """Round a positive number to the nearest integer, with 2.5 giving 3 (Python's `round` gives 2)."""
    return math.floor(value + 0.5)

"""The last step for a design that seems to cover: the exact check, and small repairs where it meets a gap."""

import math
from typing import NamedTuple

import numpy as np

from walkersim.synthesis.beyond_walker.push_apart import NO_POINTS, Pushed, push_apart

ALMOST_deg = -0.02
"""Designs whose samples have no deeper gap than this are handed to the exact check."""
MOST_REPAIRS = 12
"""How often the exact check is asked for one design."""


class Closed(NamedTuple):
    """A design after the exact check, if its samples looked good enough to ask it."""

    pushed: Pushed
    margin: float
    """In radians. If the design covers, the proven lowest one. If not, the lowest that was met: by the exact
    check, or by the samples if they show a gap deeper than `ALMOST_deg`."""

    @property
    def covers(self) -> bool:
        """Whether that is proven."""
        return self.margin >= 0


def closed(pushed: Pushed) -> Closed:
    """Ask the exact check about a design. Where it still meets a small gap, that point joins the samples, and
    the copies are pushed once more, until the design is proven to cover or is given up."""
    more_points, lowest = NO_POINTS, math.radians(pushed.margin_deg)
    for _ in range(MOST_REPAIRS):
        if pushed.margin_deg < ALMOST_deg or not pushed.is_finished:
            break
        worst = pushed.problem.proof(pushed.problem.orbits(pushed.copies))
        if worst.lower_bound >= 0:
            return Closed(pushed, worst.lower_bound)
        lowest = worst.margin
        more_points = np.concatenate([more_points, pushed.problem.point_at(worst)])
        pushed = push_apart(pushed.problem, pushed.copies, more_points)
    return Closed(pushed, min(lowest, math.radians(pushed.margin_deg), -1e-9))

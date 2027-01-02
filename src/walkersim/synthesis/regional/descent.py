"""A small optimiser for smooth functions of some tens of numbers: L-BFGS (Nocedal and Wright, Numerical
Optimization, algorithms 7.4 and 7.5).

SciPy has one. But it calls the linear algebra library even for the smallest steps, which shares each of them
among all processors: on a busy machine that took nearly all of the time, 7 ms per step where the function
itself takes less than one.
"""

from collections import deque
from collections.abc import Callable

import numpy as np

NUM_REMEMBERED = 10
"""Steps from which the curvature is guessed."""
FIRST_STEP = 0.01
"""Length of the first step; in radians for the angles of `push_apart.py`."""
SUFFICIENT = 1e-4
"""Share of the decrease promised by the gradient that a step must bring."""
MOST_HALVINGS = 20
PATIENCE, LEAST_PROGRESS = 10, 0.02
"""The search ends when so many steps together have not brought the value down by this share of it."""


def minimize(
    function: Callable[[np.ndarray], tuple[float, np.ndarray]], start: np.ndarray, num_steps: int
) -> np.ndarray:
    """Return where a function is smallest, as far as so many steps come. It gives its value and its gradient.
    A function that is 0 at its best ends the search there."""
    here, (value, gradient) = start, function(start)
    values = [value]
    remembered: deque[tuple[np.ndarray, np.ndarray, float]] = deque(maxlen=NUM_REMEMBERED)
    for _ in range(num_steps):
        length = float(np.sqrt((gradient**2).sum()))
        if value == 0 or length < 1e-12:
            break
        if len(values) > PATIENCE and value > (1 - LEAST_PROGRESS) * values[-1 - PATIENCE]:
            break
        step = _downhill(gradient, remembered) if remembered else -gradient * FIRST_STEP / length
        slope = float((step * gradient).sum())
        for _ in range(MOST_HALVINGS):
            new_value, new_gradient = function(here + step)
            if new_value <= value + SUFFICIENT * slope:
                break
            step, slope = step / 2, slope / 2
        else:
            break
        change = new_gradient - gradient
        curvature = float((step * change).sum())
        if curvature > 1e-14:
            remembered.append((step, change, curvature))
        here, value, gradient = here + step, new_value, new_gradient
        values.append(value)
    return here


def _downhill(gradient: np.ndarray, remembered: deque[tuple[np.ndarray, np.ndarray, float]]) -> np.ndarray:
    """Return the step to where the gradient would vanish with the curvature met so far (algorithm 7.4)."""
    step, shares = -gradient, []
    for moved, change, curvature in reversed(remembered):
        shares.append(float((moved * step).sum()) / curvature)
        step = step - shares[-1] * change
    _, change, curvature = remembered[-1]
    step = step * curvature / float((change**2).sum())
    for (moved, change, curvature), share in zip(remembered, reversed(shares), strict=True):
        step = step + (share - float((change * step).sum()) / curvature) * moved
    return step

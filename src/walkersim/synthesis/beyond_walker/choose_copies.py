"""Choosing k copies on the grid of a covering problem so that as little as possible stays open.

**How it is chosen.** First greedily: always the copy that covers most of what is still open. Then by local
search: one copy is taken away, mostly the one that is missed least, and put where it covers most of the open
points. Points that stay open for long count more and more, so that the search does not go around in circles.
(Weighting of this kind is a usual method for covering problems: Gao et al., "An efficient local search
heuristic with row weighting for the unicost set covering problem", European Journal of Operational Research
246, 2015.) It finds good choices, and proves nothing about better ones.

The worth of a copy at every row and step at once is a correlation, which the Fourier transform gives. The
transform is NumPy's: SciPy's leaves threads running in the process, and a later `fork` can then hang. Worths
are rounded to whole numbers, so that the same copies are chosen on every machine.
"""

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from walkersim.synthesis.beyond_walker.covering_problem import CoveringProblem

GridCopy = tuple[int, int, int]
"""Kind, row and step."""
SHARE_OF_RANDOM_REMOVALS = 0.15
RANDOMNESS_OF_THE_FIRST = 0.15
"""The first copy is not always the one of most worth, so that searches from other seeds differ."""


class Choice(NamedTuple):
    """Copies on the grid."""

    copies: list[GridCopy]
    share_open: float
    """Of the points of the grid, those that no copy covers."""


class CopyChooser:
    """The local search for one covering problem."""

    def __init__(self, problem: CoveringProblem) -> None:
        self._covered = problem.is_covered
        self._shape = problem.is_covered.shape[2:]
        self._spectrum = np.fft.rfft2(problem.is_covered)
        self._shell_of_kind = np.array([shell for shell, _ in problem.kinds])

    def choose(self, shells: Sequence[int], num_moves: int, random: np.random.Generator) -> Choice:
        """Return the best choice met within so many moves. `shells` has one entry for each copy: the shell
        that it belongs to."""
        return self.improve(self._greedy(random.permutation(np.array(shells)), random), num_moves, random)

    def improve(self, copies: list[GridCopy], num_moves: int, random: np.random.Generator) -> Choice:
        """Return the best choice met within so many moves from another one."""
        copies = list(copies)
        shells = [self._shell_of_kind[kind] for kind, _, _ in copies]
        points = [self._points_of(copy) for copy in copies]
        num_covering = np.sum(points, axis=0, dtype=np.int32)
        weights = np.ones(num_covering.shape)
        best, moved = Choice(list(copies), float((num_covering == 0).mean())), -1
        for _ in range(num_moves):
            if best.share_open == 0:
                break
            number = self._least_missed(points, num_covering, weights, moved, random)
            num_covering -= points[number]
            worth = self._worth(weights * (num_covering == 0), shells[number])
            worth[copies[number]] = -1
            copies[number], moved = _largest(worth), number
            points[number] = self._points_of(copies[number])
            num_covering += points[number]
            is_open = num_covering == 0
            weights += is_open
            if is_open.mean() < best.share_open:
                best = Choice(list(copies), float(is_open.mean()))
        return best

    def _greedy(self, shells: np.ndarray, random: np.random.Generator) -> list[GridCopy]:
        is_open = np.ones(self._covered.shape[1:], dtype=bool)
        copies: list[GridCopy] = []
        for shell in shells:
            worth = self._worth(is_open, shell)
            if not copies:
                worth += random.random(worth.shape) * RANDOMNESS_OF_THE_FIRST * worth.max()
            copies.append(_largest(worth))
            is_open &= ~self._points_of(copies[-1])
        return copies

    @staticmethod
    def _least_missed(
        points: list[np.ndarray],
        num_covering: np.ndarray,
        weights: np.ndarray,
        moved: int,
        random: np.random.Generator,
    ) -> int:
        """Return the copy to move: the one whose loss weighs least, but not the last one moved, or any."""
        if len(points) == 1 or random.random() < SHARE_OF_RANDOM_REMOVALS:
            return int(random.integers(len(points)))
        alone = weights * (num_covering == 1)
        loss = [
            np.inf if number == moved else float((alone * own).sum()) for number, own in enumerate(points)
        ]
        return int(np.argmin(loss))

    def _points_of(self, copy: GridCopy) -> np.ndarray:
        """Return which points a copy covers, `[place, row, step]`: a shifted copy does the same earlier."""
        kind, row, step = copy
        return np.roll(self._covered[kind], (-row, -step), axis=(1, 2))

    def _worth(self, weights: np.ndarray, shell: int) -> np.ndarray:
        """Return the sum of the weights `[place, row, step]` that each copy covers, `[kind, row, step]`.
        Copies of other shells get -1."""
        spectrum = np.conj(np.fft.rfft2(weights))[None] * self._spectrum
        worth = np.rint(np.fft.irfft2(spectrum.sum(axis=1), self._shape))
        worth[self._shell_of_kind != shell] = -1
        return worth


def _largest(worth: np.ndarray) -> GridCopy:
    return tuple(int(number) for number in np.unravel_index(worth.argmax(), worth.shape))

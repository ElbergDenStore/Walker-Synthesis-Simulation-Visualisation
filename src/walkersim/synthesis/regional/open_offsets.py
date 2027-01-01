"""The places over the Earth of a constellation that are still to be decided, in a search that rules out one
range after the other (`settle.py`)."""

import numpy as np


class OpenOffsets:
    """The offsets, from 0 to a period, for which no gap is known yet. Angles in radians."""

    def __init__(self, period: float, pieces: list[tuple[float, float]] | None = None) -> None:
        self.period = period
        self.pieces = [(0.0, period)] if pieces is None else pieces
        """First and last offset of each piece."""

    def without(self, first: np.ndarray, last: np.ndarray) -> "OpenOffsets":
        """Return what is left without the ranges from `first` to `last`, `[range]`, and those a whole number
        of periods away."""
        if (last - first >= self.period).any():
            return OpenOffsets(self.period, [])
        first, last = first % self.period, last - (first // self.period) * self.period
        ranges = sorted(
            [*zip(first.tolist(), last.tolist(), strict=True)]
            + [*zip((first - self.period).tolist(), (last - self.period).tolist(), strict=True)]
        )
        pieces = []
        for start, end in self.pieces:
            for from_here, to_here in ranges:
                if to_here <= start:
                    continue
                if from_here >= end:
                    break
                if from_here > start:
                    pieces.append((start, from_here))
                start = to_here
            if start < end:
                pieces.append((start, end))
        return OpenOffsets(self.period, pieces)

    def random_ones(self, count: int, random: np.random.Generator) -> np.ndarray:
        """Return open offsets, the same number from each piece, and more or less `count`."""
        per_piece = max(count // len(self.pieces), 1)
        first, last = np.array(self.pieces).T
        return (first + random.random((per_piece, len(first))) * (last - first)).ravel()

    @property
    def middle_of_widest(self) -> float:
        """The middle of the widest open piece."""
        first, last = max(self.pieces, key=lambda piece: piece[1] - piece[0])
        return (first + last) / 2

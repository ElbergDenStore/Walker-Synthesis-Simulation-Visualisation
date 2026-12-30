"""Which channel each beam of a hexagonal grid uses, so that beams on the same channel are far apart.

The classic pattern of cellular networks (V. H. MacDonald, "The Cellular Concept", Bell System Technical
Journal, 1979), also behind the reuse options of 3GPP TR 38.821, 6.1.1.1. From a cell, go i cells along one
of the hexagonal directions, turn 60 degrees and go j cells: there is the nearest cell on the same channel.
The six such cells around every cell form a coarser hexagonal lattice, and N = i^2 + i j + j^2 shifted copies
of it fill the grid. So a hexagonal grid can be divided among N = 1, 3, 4, 7, 9, 12, 13, ... channels and no
other number.
"""

import math

import numpy as np


def cluster_steps(num_channels: int) -> tuple[int, int] | None:
    """Return i and j with i^2 + i j + j^2 = `num_channels` and i >= j, or None if there are none."""
    largest = math.isqrt(max(num_channels, 0))
    for i in range(1, largest + 1):
        for j in range(i + 1):
            if i * i + i * j + j * j == num_channels:
                return i, j
    return None


def reuse_channels(column: np.ndarray, row: np.ndarray, num_channels: int) -> np.ndarray:
    """Return the channel of each cell, from 0 to `num_channels` - 1.

    `column` and `row` count steps along two hexagonal directions 60 degrees apart. Two cells have the same
    channel exactly if the way between them is a whole number of steps along a = (i, j) and b = (-j, i + j),
    which is a turned by 60 degrees. A cell's position in units of a and b is (along_a, along_b) / N, so cells
    with the same remainders after division by N belong together.
    """
    steps = cluster_steps(num_channels)
    if steps is None:
        raise ValueError(f"a hexagonal grid cannot have {num_channels} channels, only 1, 3, 4, 7, 9, 12, ...")
    i, j = steps
    along_a = column * (i + j) + row * j
    along_b = row * i - column * j
    remainders = (along_a % num_channels) * num_channels + along_b % num_channels
    return np.unique(remainders, return_inverse=True)[1]

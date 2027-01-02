"""The points of the exact check evaluated on a GPU, many constellations at once.

    device = DeviceWaves("gpu")
    sines = device.highest_satellites(patterns, points, pattern_of_point)
    worst = find_worst_point(device.pattern(pattern), geometry, ...)

The results are those of `Pattern.highest_satellite`, to the last bit: the device only says which satellite is
highest, and the processor computes its elevation in double precision. docs/gpu.md says why no verdict can
depend on the device, and why no search uses this yet: the processor is fast enough without it.
"""

from collections.abc import Sequence

import numpy as np

from walkersim import gpu
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.processors import threads_or_all_processors


class DeviceWaves:
    """One OpenCL device, ready to evaluate waves of points."""

    def __init__(self, device: str, num_threads: int | None = 1) -> None:
        """`device` is a name as in `walkersim.gpu`. `num_threads` is how many processors do the part in
        double precision; None means all."""
        self._finder = gpu._gpu.HighestSatelliteFinder(gpu.device_index(device))
        self._num_threads = threads_or_all_processors(num_threads)

    def highest_satellites(
        self, patterns: Sequence[Pattern], points: np.ndarray, pattern_of_point: np.ndarray
    ) -> np.ndarray:
        """Return the sine of the elevation of the highest satellite, `[point]`.

        `points` are `[point, (latitude, longitude, phase)]` in radians, and `pattern_of_point` says under
        which of the patterns each of them lies.
        """
        return self._finder.sines(*_as_arrays(patterns), points, pattern_of_point, self._num_threads)

    def satellites_named(
        self, patterns: Sequence[Pattern], points: np.ndarray, pattern_of_point: np.ndarray
    ) -> np.ndarray:
        """Return what the device alone says, `[point]`: the number of the highest satellite, or
        `walkersim._gpu.UNDECIDED_SATELLITE` where single precision cannot tell."""
        return self._finder.find(*_as_arrays(patterns), points, pattern_of_point)

    def pattern(self, pattern: Pattern) -> "PatternOnDevice":
        """Return a pattern that `find_worst_point` takes in place of this one."""
        return PatternOnDevice(self, pattern)


class PatternOnDevice:
    """A `Pattern` whose points are evaluated on a device."""

    def __init__(self, device: DeviceWaves, pattern: Pattern) -> None:
        self._device, self._pattern = device, pattern
        self.orbit_radius_m = pattern.orbit_radius_m

    def highest_satellite(self, points: np.ndarray, rank: int = 1) -> np.ndarray:
        """Return what `Pattern.highest_satellite` returns, for the highest satellite only.

        A satellite that a faulty device names stands at most as high as the highest, so it cannot create
        coverage. It can stand higher than the second highest, so a proof for more than one satellite in view
        would rest on the device.
        """
        if rank != 1:
            raise ValueError(
                f"a device finds the highest satellite, not number {rank} from the top: a requirement of "
                "more than one satellite in view is checked on the processor only"
            )
        return self._device.highest_satellites([self._pattern], points, np.zeros(len(points), dtype=np.int32))


def _as_arrays(patterns: Sequence[Pattern]) -> tuple[list[float], list[np.ndarray]]:
    """Return the orbit radius of each pattern, and its directions `[6, satellite]`."""
    return [pattern.orbit_radius_m for pattern in patterns], [pattern.directions for pattern in patterns]

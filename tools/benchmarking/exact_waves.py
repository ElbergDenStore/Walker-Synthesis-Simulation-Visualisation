"""Times of the exact check's arithmetic: which satellite is highest above each of many points.

One wave holds the first points that a search looks at, for many constellations of one size. The processor
takes the constellations side by side on all its threads. A device takes the whole wave at once.
"""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

import numpy as np

from walkersim import gpu
from walkersim.exact_coverage.device_waves import DeviceWaves
from walkersim.exact_coverage.worst_point import Pattern
from walkersim.propagation import walker_delta_orbits


@dataclass(frozen=True)
class WaveCase:
    """`num_patterns` constellations that differ in their inclination, each with as many points."""

    num_patterns: int
    points_per_pattern: int
    num_planes: int
    sats_per_plane: int


SMALL_CONSTELLATIONS = WaveCase(8000, 64, 4, 14)
"""All candidates of about seven sizes of the paper's search at 1000 km, at their first look."""
LARGE_CONSTELLATIONS = WaveCase(64, 2048, 40, 40)
"""What a band at a low orbit with a high minimum elevation would need."""


def make_wave(case: WaveCase) -> tuple[list[Pattern], np.ndarray, np.ndarray]:
    """Return the patterns, the points `[point, 3]` and the pattern of each point."""
    patterns = [
        Pattern(walker_delta_orbits(1000e3, inclination, case.num_planes, case.sats_per_plane, 1), np.eye(3))
        for inclination in np.linspace(60, 90, case.num_patterns)
    ]
    pattern_of_point = np.repeat(np.arange(case.num_patterns, dtype=np.int32), case.points_per_pattern)
    points = np.random.default_rng(0).uniform([0.95, 0, 0], [1.46, 1.57, 0.45], (len(pattern_of_point), 3))
    return patterns, points, pattern_of_point


def on_the_processor(patterns: list[Pattern], points: np.ndarray, num_threads: int) -> np.ndarray:
    """Return the sines with the kernel that a search uses; every pattern has equally many points."""
    parts = np.split(points, len(patterns))
    with ThreadPoolExecutor(num_threads) as threads:
        return np.concatenate(list(threads.map(Pattern.highest_satellite, patterns, parts)))


def print_wave_times(devices: list, case: WaveCase, repeats: int) -> bool:
    """Print a table of times, and return whether every device gave the numbers of the processor."""
    num_threads = os.cpu_count() or 1
    wave = make_wave(case)
    patterns, points, _ = wave
    num_sats = case.num_planes * case.sats_per_plane
    print(
        f"\nExact check: {len(points)} points under {len(patterns)} constellations of {num_sats} satellites"
    )
    print(f"{'time (ms)':>10}{'device only':>13}{'speed-up':>10}{'results':>12}{'undecided':>12}")

    processor_s, expected = _shortest(repeats, partial(on_the_processor, patterns, points, num_threads))
    print(f"{processor_s * 1e3:10.0f}{'-':>13}{1:10.1f}{'reference':>12}{'-':>12}  processor", flush=True)
    all_equal = True
    for device in devices:
        waves = DeviceWaves(device.name, num_threads)
        device_s, sines = _shortest(repeats, partial(waves.highest_satellites, *wave))
        alone_s, named = _shortest(repeats, partial(waves.satellites_named, *wave))
        is_equal = np.array_equal(sines, expected)
        all_equal = all_equal and is_equal
        undecided = (named == gpu._gpu.UNDECIDED_SATELLITE).mean()
        print(
            f"{device_s * 1e3:10.0f}{alone_s * 1e3:13.0f}{processor_s / device_s:10.1f}"
            f"{'identical' if is_equal else 'DIFFERENT':>12}{undecided:12.1e}  {device.name}",
            flush=True,
        )
    print("device only: without the part in double precision; with copying the wave to the device")
    return all_equal


def _shortest(repeats: int, compute) -> tuple[float, np.ndarray]:
    """Return the shortest wall time and the result."""
    times_s = []
    for _ in range(repeats):
        begin_s = time.perf_counter()
        result = compute()
        times_s.append(time.perf_counter() - begin_s)
    return min(times_s), result

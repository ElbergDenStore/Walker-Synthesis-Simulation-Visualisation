"""Time the coverage simulation on the processor and on every OpenCL device, and compare the counts.

Run from the repository root, after `make gpu` (docs/gpu.md):

    uv run --no-sync python -m tools.gpu_benchmark

The case is the largest one that the paper's reviewers ask for: 21 460 users at 21 460 time steps, under 60
satellites. `--time-steps 1000` makes it shorter.
"""

import argparse
import os
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from walkersim import _core, gpu
from walkersim.propagation import kepler_propagator, walker_delta_orbits
from walkersim.users import equal_area_users

NUM_UES = 21_460
NUM_TIME_STEPS = 21_460
DURATION_s = 7 * 86400
MIN_ELEVATION_deg = 20.0
STEPS_TO_INSPECT = 200
"""How many time steps are used to measure how often single precision cannot decide."""


def main(arguments: list[str] | None = None) -> int:
    """Run the benchmark and print a table. Return 1 if a device is missing or its counts differ."""
    parser = argparse.ArgumentParser(description="Time the coverage simulation on every device.")
    parser.add_argument("--time-steps", type=int, default=NUM_TIME_STEPS)
    parser.add_argument("--repeats", type=int, default=3, help="the shortest of so many runs counts")
    options = parser.parse_args(arguments)

    try:
        devices = gpu.devices()
    except LookupError as error:
        print(error, file=sys.stderr)
        return 1

    problem = large_case(options.time_steps)
    propagator, latitude_deg, _, times_s, _ = problem
    print(f"{len(latitude_deg)} users, {len(times_s)} time steps, {propagator.num_sats} satellites")
    print(f"{'time (s)':>10}{'speed-up':>10}{'counts':>12}{'recounted':>12}  device")

    threads = os.cpu_count() or 1
    processor_s, expected = shortest_run(options.repeats, _core.simulate_coverage, *problem, threads)
    print(f"{processor_s:10.2f}{1:10.1f}{'reference':>12}{'':>12}  {processor_name()}, {threads} threads")

    all_equal = True
    for index, device in enumerate(devices):
        device_s, counts = shortest_run(options.repeats, gpu.coverage_kernel(device.name), *problem, threads)
        is_equal = all(np.array_equal(counts[name], expected[name]) for name in expected)
        all_equal = all_equal and is_equal
        print(
            f"{device_s:10.2f}{processor_s / device_s:10.1f}{'identical' if is_equal else 'DIFFERENT':>12}"
            f"{share_recounted(index, problem):>12.1e}  {describe(device)}"
        )
    print("recounted: share of users x time steps that the device leaves to the processor")
    if not any(device.is_gpu for device in devices):
        print("No GPU was found, so this says nothing about the speed of one (docs/gpu.md).")
    return 0 if devices and all_equal else 1


def large_case(num_time_steps: int) -> tuple:
    """Return propagator, latitudes, longitudes, times and elevation limit."""
    orbits = walker_delta_orbits(1000e3, 75.0, num_planes=4, sats_per_plane=15, phasing=2)
    propagator = kepler_propagator(orbits, datetime(2025, 6, 1, 12, tzinfo=UTC))
    users = equal_area_users((54, 83), (-180, 180), NUM_UES)
    times_s = np.arange(num_time_steps) * DURATION_s / NUM_TIME_STEPS
    return propagator, users.latitude_deg, users.longitude_deg, times_s, MIN_ELEVATION_deg


def shortest_run(repeats: int, count, *problem) -> tuple[float, dict[str, np.ndarray]]:
    """Return the shortest wall time and the counts."""
    times_s = []
    for _ in range(repeats):
        start_s = time.perf_counter()
        counts = count(*problem)
        times_s.append(time.perf_counter() - start_s)
    return min(times_s), counts


def share_recounted(device_index: int, problem: tuple) -> float:
    """Return the share of cells in which single precision cannot tell, from the first time steps."""
    propagator, latitude_deg, longitude_deg, times_s, min_elevation_deg = problem
    num_visible = gpu._gpu.visible_on_device(
        device_index, propagator, latitude_deg, longitude_deg, times_s[:STEPS_TO_INSPECT], min_elevation_deg
    )
    return float((num_visible == gpu._gpu.UNDECIDED).mean())


def describe(device) -> str:
    kind = "GPU" if device.is_gpu else "not a GPU"
    precision = "has" if device.has_double_precision else "no"
    return f"{device.name} ({kind}, {precision} double precision, driver {device.driver_version})"


def processor_name() -> str:
    """Return the name of the processor, on Linux as in /proc/cpuinfo."""
    cpuinfo = Path("/proc/cpuinfo")
    lines = cpuinfo.read_text(encoding="utf-8").splitlines() if cpuinfo.exists() else []
    names = [line.split(":", 1)[1].strip() for line in lines if line.startswith("model name")]
    return names[0] if names else platform.processor()


if __name__ == "__main__":
    sys.exit(main())

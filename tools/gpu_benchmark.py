"""Time the coverage simulation and the exact check on the processor and on every OpenCL device, and compare
the results.

Run from the repository root, after `make gpu` (docs/gpu.md):

    uv run --no-sync python -m tools.gpu_benchmark

It prints the devices found and a table: the time of the processor and of each device, whether all counts are
the same, and the share of cells (a user at a time step) that single precision left to the processor. If there
is no device or no GPU, it says what is missing.

The case is the largest one that the paper's reviewers ask for: 21 460 users at 21 460 time steps, under 60
satellites. `--time-steps 1000` makes it shorter.

Two more tables are about the exact check: waves of points under many constellations, small ones as in the
search of the paper and large ones (tools/benchmarking/exact_waves.py).
"""

import argparse
import os
import platform
import sys
import time
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import numpy as np

from tools.benchmarking.exact_waves import LARGE_CONSTELLATIONS, SMALL_CONSTELLATIONS, print_wave_times
from walkersim import _core, gpu
from walkersim.propagation import kepler_propagator, walker_delta_orbits
from walkersim.users import equal_area_users

NUM_UES = 21_460
NUM_TIME_STEPS = 21_460
DURATION_s = 7 * 86400
MIN_ELEVATION_deg = 20.0
INTEL_DRIVER_PACKAGE = "intel-opencl-icd"
STEPS_TO_INSPECT = 200
"""How many time steps are used to measure how often single precision cannot decide."""


def main(arguments: list[str] | None = None) -> int:
    """Run the benchmark and print a table. Return 1 if there is no device or its counts differ."""
    parser = argparse.ArgumentParser(description="Time the coverage simulation on every device.")
    parser.add_argument("--time-steps", type=int, default=NUM_TIME_STEPS)
    parser.add_argument("--repeats", type=int, default=3, help="the shortest of so many runs counts")
    options = parser.parse_args(arguments)

    if gpu._gpu is None:
        print("This build has no GPU part. It takes the package ocl-icd-opencl-dev, then `make gpu`:")
        print("    sudo apt install ocl-icd-opencl-dev && make gpu")
        print(f"Python says: {gpu._import_error}")
        return 1
    devices = gpu.devices()
    print_devices(devices)
    if not devices:
        return 1
    all_equal = print_times(devices, large_case(options.time_steps), options.repeats)
    for case in (SMALL_CONSTELLATIONS, LARGE_CONSTELLATIONS):
        all_equal = print_wave_times(devices, case, options.repeats) and all_equal
    if not any(device.is_gpu for device in devices):
        print("This says nothing about the speed of a GPU, because none was found.")
    return 0 if all_equal else 1


def print_devices(devices: list) -> None:
    """List the devices and, if no GPU is among them, say what to do about it."""
    print("OpenCL devices found:" if devices else "No OpenCL device was found.")
    for device in devices:
        print(f"  {describe(device)}")
    if not any(device.is_gpu for device in devices):
        print(f"No GPU was found. {why_no_gpu()}")


def print_times(devices: list, problem: tuple, repeats: int) -> bool:
    """Time the processor and every device, print a table, and return whether all counts are the same."""
    propagator, latitude_deg, _, times_s, _ = problem
    threads = os.cpu_count() or 1
    print(f"\n{len(latitude_deg)} users, {len(times_s)} time steps, {propagator.num_sats} satellites")
    print(f"Shortest of {repeats} runs, {threads} threads on the processor in every row\n")
    print(f"{'time (s)':>10}{'speed-up':>10}{'counts':>12}{'recounted':>12}  what counts", flush=True)

    processor_s, expected = shortest_run(repeats, _core.simulate_coverage, *problem, threads)
    print(
        f"{processor_s:10.2f}{1:10.1f}{'reference':>12}{'-':>12}  processor: {processor_name()}", flush=True
    )

    all_equal = True
    for index, device in enumerate(devices):
        on_device = partial(gpu._gpu.simulate_coverage, index)  # by place, as two devices can share a name
        device_s, counts = shortest_run(repeats, on_device, *problem, threads)
        is_equal = all(np.array_equal(counts[name], expected[name]) for name in expected)
        all_equal = all_equal and is_equal
        verdict = "identical" if is_equal else "DIFFERENT"
        kind = "GPU" if device.is_gpu else "not a GPU"
        recounted = share_recounted(index, problem)
        print(
            f"{device_s:10.2f}{processor_s / device_s:10.1f}{verdict:>12}{recounted:>12.1e}"
            f"  {kind}: {device.name}",
            flush=True,
        )
    print("\ncounts: the totals of every user, compared with those of the processor")
    print(
        f"recounted: share of users x time steps left to the processor, in the first {STEPS_TO_INSPECT} steps"
    )
    return all_equal


def why_no_gpu() -> str:
    """Say what to do on a machine with an Intel GPU, the kind this was written for."""
    if not any(Path("/etc/OpenCL/vendors").glob("intel*.icd")):
        return (
            f"The driver for Intel GPUs is missing:\n    sudo apt install {INTEL_DRIVER_PACKAGE}\n"
            "A GPU of another maker needs that maker's OpenCL driver."
        )
    return (
        f"The driver for Intel GPUs ({INTEL_DRIVER_PACKAGE}) is installed, but it found none. "
        "Perhaps you may not open /dev/dri/renderD128: docs/gpu.md says what to do."
    )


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

"""The machine the benchmark runs on: a lock so that only one benchmark runs at a time, how busy other
programs keep the processors, and what to write down about the machine and the build. Linux only.
"""

import fcntl
import hashlib
import json
import os
import platform
import shlex
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

LOCK_FILE = Path("/tmp/walkersim-benchmark.lock")
"""One file for all checkouts and worktrees on the machine."""

QUIET_CPUS = 0.25
"""Up to this many processors in use by other programs, the machine counts as quiet."""


@contextmanager
def only_benchmark_running(lock_file: Path = LOCK_FILE) -> Iterator[None]:
    """Wait until no other benchmark runs, and keep others waiting during the `with` block.

    The system releases the lock when the process ends, however it ends. A job that is not a benchmark can
    stay out of the way with `flock --shared /tmp/walkersim-benchmark.lock COMMAND`: it then waits for a
    running benchmark, and a benchmark waits for it.
    """
    with open(lock_file, "a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"waiting for whoever holds {lock_file}", flush=True)
            fcntl.flock(file, fcntl.LOCK_EX)
        yield


def busy_cpu_s() -> float:
    """Return how long all processors together have been busy since the machine started, for any program.

    Time that the host of a virtual machine gave to other machines ("steal") counts as busy.
    """
    fields = Path("/proc/stat").read_text(encoding="ascii").splitlines()[0].split()
    user, nice, system, _idle, _iowait, interrupts, soft_interrupts, steal = map(int, fields[1:9])
    ticks = user + nice + system + interrupts + soft_interrupts + steal
    return ticks / os.sysconf("SC_CLK_TCK")


def wait_until_quiet(patience_s: float) -> float:
    """Wait until other programs leave the processors alone, at most `patience_s`. Return the time waited."""
    LOOK_FOR_s = 0.2
    start_s = time.perf_counter()
    while (waited_s := time.perf_counter() - start_s) < patience_s:
        busy_before_s, before_s = busy_cpu_s(), time.perf_counter()
        time.sleep(LOOK_FOR_s)
        if (busy_cpu_s() - busy_before_s) / (time.perf_counter() - before_s) <= QUIET_CPUS:
            break
    return waited_s


def describe_machine() -> dict[str, Any]:
    """Return what about the machine shapes a time."""
    cpu_info = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
    model = next(
        (line.split(":")[1].strip() for line in cpu_info if line.startswith("model name")), "unknown"
    )
    return {
        "cpu": model,
        "num_cpus": os.cpu_count(),
        "kernel": platform.release(),
        "load_average": os.getloadavg(),
    }


def describe_build(module_path: Path, checkout: Path) -> dict[str, str]:
    """Return how the compiled module at `module_path` was made.

    The compiler and its flags are those of the build folder of `checkout` that holds the same module.
    """
    sha256 = _sha256(module_path)
    build = {"module_sha256": sha256[:16], "compiler": "unknown", "flags": "unknown"}
    for built_module in checkout.glob(f"build/*/{module_path.name}"):
        if _sha256(built_module) != sha256:
            continue
        commands = json.loads((built_module.parent / "compile_commands.json").read_text(encoding="utf-8"))
        command = next(entry["command"] for entry in commands if "src/core" in entry["file"])
        compiler, *arguments = shlex.split(command)
        version = subprocess.run([compiler, "--version"], capture_output=True, text=True, check=True).stdout
        build["compiler"] = version.splitlines()[0]
        build["flags"] = " ".join(a for a in arguments if a.startswith(("-O", "-m", "-f", "-g", "-std")))
    return build


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

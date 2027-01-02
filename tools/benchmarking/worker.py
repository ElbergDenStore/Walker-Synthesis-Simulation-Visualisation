"""The process that does the timed work, with the `walkersim` of one checkout.

Two checkouts cannot be imported into one Python, so `measure.py` starts one worker for each and asks them in
turn. The cases and the expected results are always those next to this file; only `walkersim` differs.

A worker reads one request per line from its input and answers with one line, both JSON.
"""

import json
import subprocess
import sys
import time
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from tools.benchmarking.cases import CASES, Case
from tools.benchmarking.checks import differences, read_expected
from tools.benchmarking.machine import busy_cpu_s, describe_build
from walkersim import _core
from walkersim.provenance import git_state, package_versions


class Worker:
    """A running worker process, seen from the outside."""

    def __init__(self, checkout: Path) -> None:
        """Start a worker that imports `walkersim` from `checkout`, in which `make` must have been run."""
        # Each checkout has a Python environment of its own, linked to its own `walkersim`.
        python = checkout.resolve() / ".venv/bin/python"
        self._process = subprocess.Popen(
            [python, "-m", "tools.benchmarking.worker"],
            cwd=Path(__file__).parents[2],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.code = self.ask()
        """What `describe_code` says of it."""
        if Path(self.code["checkout"]) != checkout.resolve():
            raise RuntimeError(f"{python} imports walkersim from {self.code['checkout']}: run make there")

    def ask(self, **request: Any) -> dict[str, Any]:
        """Send a request to `answer` in the worker and return its result."""
        self._process.stdin.write(json.dumps(request) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        if not line:
            raise RuntimeError(f"the worker stopped at the request {request}; its error is above")
        return json.loads(line)

    def close(self) -> None:
        """Let the process end."""
        self._process.stdin.close()
        self._process.wait()


def answer(case: str | None = None, num_threads: int = 1, num_calls: int = 1) -> dict[str, Any]:
    """Run a case `num_calls` times, or describe the build if no case is named."""
    if case is None:
        return describe_code()
    return run_case(next(c for c in CASES if c.name == case), num_threads, num_calls)


def run_case(case: Case, num_threads: int, num_calls: int) -> dict[str, Any]:
    """Time `num_calls` calls in a row, then check the result of the last one."""
    function = _prepared(case)
    busy_before_s, own_before_s = busy_cpu_s(), time.process_time()
    begin_s = time.perf_counter()
    for _ in range(num_calls):
        result = function(num_threads)
    wall_s = time.perf_counter() - begin_s
    own_cpu_s = time.process_time() - own_before_s
    others_cpu_s = busy_cpu_s() - busy_before_s - own_cpu_s
    return {
        "seconds_per_call": wall_s / num_calls,
        "other_cpus": max(others_cpu_s / wall_s, 0.0),
        "problems": differences(case.describe(result), read_expected(case.name)),
    }


@cache
def _prepared(case: Case) -> Callable[[int], Any]:
    return case.prepare()


def describe_code() -> dict[str, Any]:
    """Return which code this worker runs and how it was compiled."""
    module_path = Path(_core.__file__)
    checkout = module_path.parents[2]
    return {
        "checkout": str(checkout),
        "git": git_state(),
        "build": describe_build(module_path, checkout),
        "versions": package_versions(),
    }


def main() -> None:
    """Answer requests until the input ends."""
    for line in sys.stdin:
        print(json.dumps(answer(**json.loads(line))), flush=True)


if __name__ == "__main__":
    main()

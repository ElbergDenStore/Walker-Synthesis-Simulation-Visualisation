"""Sharing out work: the order of the results, and no process left behind."""

import os
import signal
import subprocess
import sys
import time

import pytest

from walkersim.synthesis.parallel import parallel_map


def square(number: int) -> int:
    return number**2


@pytest.mark.parametrize("num_processes", [1, 3])
@pytest.mark.parametrize("count", [0, 1, 32, 33, 1000])
def test_the_results_are_in_the_order_of_the_items(num_processes: int, count: int) -> None:
    with parallel_map(num_processes) as map_in_order:
        assert map_in_order(square, list(range(count))) == [number**2 for number in range(count)]


def test_the_processes_end_when_the_program_is_killed() -> None:
    script = """
import os, time
from walkersim.synthesis.parallel import parallel_map
def pid_after_a_while(_):
    time.sleep(0.01)
    return os.getpid()
with parallel_map(2) as map_in_order:
    print(*set(map_in_order(pid_after_a_while, range(200))), flush=True)
    time.sleep(60)
"""
    program = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
    pids = [int(pid) for pid in program.stdout.readline().split()]
    assert len(pids) == 2
    program.send_signal(signal.SIGKILL)
    program.wait()
    deadline_s = time.monotonic() + 10
    while any(is_running(pid) for pid in pids) and time.monotonic() < deadline_s:
        time.sleep(0.05)
    assert not any(is_running(pid) for pid in pids)


def is_running(pid: int) -> bool:
    """Whether the process exists and is more than an entry that nobody has collected yet."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as file:
            return file.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return os.path.exists(f"/proc/{pid}")

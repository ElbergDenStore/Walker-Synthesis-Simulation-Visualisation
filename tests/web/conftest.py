"""What the tests of the website share: small searches, and a program that stands in for `walkersim`."""

import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from walkersim.web.job_types import JobRequest
from walkersim.web.worker import PROGRAM

SMALL_SEARCH = """
task = "synthesize"
kind = "delta"
verification = "exact"
orbit_heights_km = [1000, 1200]
latitude_range_deg = [54.6, 57.8]
min_elevation_deg = 10
num_planes_range = [2, 4]
sats_per_plane_range = [8, 12]
inclination_deg = { first = 60, last = 70, count = 3 }
target_num_candidates = 1
"""

STAND_IN = """
import pathlib, sys, time
pathlib.Path("starts.txt").open("a").write(" ".join(sys.argv[1:]) + "\\n")
print("said by the program", flush=True)
{body}
"""


def request_for(name: str, work: float = 1.0) -> JobRequest:
    """Return a request that differs from others by its name only."""
    return JobRequest("search", f"# {name}\n{SMALL_SEARCH}", work, "search delta exact")


def wait_until(condition: Callable[[], object], seconds: float = 20.0) -> None:
    """Return as soon as the condition holds, or fail."""
    ends_at = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < ends_at, "waited too long"
        time.sleep(0.02)


def free_port() -> int:
    """Return the number of a port on which nobody listens."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


def is_listening(port: int) -> bool:
    with socket.socket() as attempt:
        return attempt.connect_ex(("127.0.0.1", port)) == 0


@contextmanager
def running_server(data: Path, *options: str) -> Iterator[tuple[int, subprocess.Popen]]:
    """Start `walkersim serve` as a person does, give its port and process, and stop it at the end."""
    port = free_port()
    arguments = [*PROGRAM, "serve", "--port", str(port), "--data", str(data), *options]
    server = subprocess.Popen(arguments, stdout=subprocess.DEVNULL)
    try:
        wait_until(lambda: server.poll() is not None or is_listening(port), 60)
        assert server.poll() is None, "the server has stopped"
        yield port, server
        if server.poll() is None:
            server.send_signal(signal.SIGINT)
            server.wait(30)
    finally:
        server.kill()
        server.wait()


@pytest.fixture
def stand_in(tmp_path: Path) -> Iterator[Callable[[str], tuple[str, ...]]]:
    """Return a function that makes a program with the given body, to run instead of `walkersim`."""

    def make(body: str) -> tuple[str, ...]:
        path = tmp_path / "stand_in.py"
        path.write_text(STAND_IN.format(body=body), encoding="utf-8")
        return (sys.executable, str(path))

    yield make

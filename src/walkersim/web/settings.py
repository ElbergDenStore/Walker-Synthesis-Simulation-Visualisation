"""What the owner of a server can change, read from one TOML file. The defaults are safe on a laptop.

The file has one line per setting that differs, such as `max_minutes = 60`. docs/server.md lists them all.
"""

import dataclasses
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class ServerSettings:
    """The limits of a server. Whatever would pass one of them is refused with a sentence that names it."""

    num_workers: int = 1
    """Jobs that run at the same time."""
    threads_per_job: int = 0
    """Processors that one job uses. 0 shares all but one of the machine's between the workers."""
    niceness: int = 10
    """How much a job stands back for other programs on the machine: 0 not at all, 19 the most."""

    max_minutes: float = 30.0
    """A job that takes longer is stopped."""
    max_memory_GB: float = 4.0
    """A job of which one process needs more fails (on Linux). A search has a process per processor."""
    max_file_GB: float = 1.0
    """The largest single file that a job may write (on Linux)."""
    min_free_disk_GB: float = 2.0
    """With less free space, no new job is taken."""

    max_waiting_per_visitor: int = 20
    max_waiting: int = 200
    """Jobs in the queue, of all visitors together."""
    max_stored_jobs: int = 1000
    """Of the finished jobs, the oldest beyond this number are deleted with their results."""

    max_text_bytes: int = 20_000
    """The longest configuration, and the longest request of any kind."""
    max_orbit_heights: int = 100
    max_designs_per_height: int = 3_000_000
    """Combinations of rings, satellites per ring, phasing and inclination. All are in memory at once."""
    max_designs: int = 100_000_000
    """The same times the orbit heights of a search."""
    max_satellites: int = 5_000
    """In the largest constellation that is searched or simulated."""
    max_users_times_steps: int = 5_000_000
    """Of a simulation, or of one stage of a sampled search. All results are in memory at once."""
    max_simulation_work: int = 2_000_000_000
    """Users times time steps times satellites."""

    @property
    def num_threads(self) -> int:
        """Processors for one job."""
        shared = max((os.cpu_count() or 2) - 1, 1) // max(self.num_workers, 1)
        return self.threads_per_job or max(shared, 1)


def load_settings(path: Path | None) -> ServerSettings:
    """Read the settings file, or return the defaults if there is none. A ValueError names a wrong entry."""
    if path is None:
        return ServerSettings()
    with open(path, "rb") as file:
        table = tomllib.load(file)
    types = {field.name: type(field.default) for field in dataclasses.fields(ServerSettings)}
    for name, value in table.items():
        if name not in types:
            raise ValueError(f"{path}: unknown setting '{name}', known are: {', '.join(types)}")
        is_number = type(value) is types[name] or (types[name] is float and type(value) is int)
        if not is_number or value < 0:
            raise ValueError(f"{path}: {name} is {value!r}, expected a number of 0 or more")
    return ServerSettings(**table)

"""What the owner of a server can change, read from TOML files. The defaults suit a laptop and its owner.

A file has one line per setting that differs, such as `max_minutes = 60`. `walkersim serve --public` reads
data/public.toml, the limits of a site for everybody; a file of the owner's own goes before it. docs/server.md
lists them all.
"""

import dataclasses
import ipaddress
import math
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

PUBLIC_SETTINGS = Path(__file__).parent / "data/public.toml"
GIGABYTE = 1024**3
SHARE_FOR_SEARCH = 0.85
"""Of the time of a job. The pictures take about 15 seconds of one processor."""
SHARE_THAT_IS_SURE = 0.6
"""Of the time that a job may search. The expectation can be too low by more than half."""

ADDRESSES_OF_PAGES = ("repository_address", "paper_address")
"""The settings that a page shows as a link."""


@dataclass(frozen=True, kw_only=True)
class ServerSettings:
    """The limits of a server. Whatever would pass one of them is refused with a sentence that names it."""

    num_workers: int = 1
    """Jobs that run at the same time."""
    threads_per_job: int = 0
    """Processors that one job uses. 0 shares all but one of the machine's between the workers."""
    niceness: int = 10
    """How much a job stands back for other programs on the machine: 0 not at all, 19 the most."""
    device: str = ""
    """The GPU that counts the visible satellites of a simulation: "gpu" for the first one, or a name
    (`walkersim.gpu`). It can only count, so the engineers' figures are made without it (job_commands.py).
    Empty: the processor does it."""
    proxy_address: str = ""
    """The address from which a proxy in front of this server connects, such as "127.0.0.1". Only from there
    is `X-Forwarded-For` believed. Empty: there is no proxy, and a visitor is where the connection comes
    from."""

    repository_address: str = "https://github.com/ElbergDenStore/Walker-Synthesis-Simulation-Visualisation"
    """Where the pages say that the program can be had, for whoever wants to run it. Empty: they say to ask
    the owner."""
    paper_address: str = ""
    """Where the paper can be read for which the program was written. Empty: the pages name it without a
    link."""

    max_minutes: float = 30.0
    """A job that takes longer is stopped."""
    max_memory_GB: float = 4.0
    """A job whose processes together need more is stopped (on Linux)."""
    max_file_GB: float = 1.0
    """The largest single file that a job may write (on Linux)."""

    max_stored_GB: float = 20.0
    """With more results than this, the oldest are deleted."""
    max_stored_jobs: int = 1000
    """Of the finished jobs, the oldest beyond this number are deleted with their results."""
    max_failed_jobs: int = 100
    """The same for jobs that failed or were cancelled while they ran."""
    min_free_disk_GB: float = 2.0
    """With less free space, the oldest results are deleted before a job starts. If that cannot be enough, no
    new job is taken."""

    max_waiting_per_visitor: int = 20
    max_waiting_per_address: int = 200
    """Jobs in the queue that were asked for from one network address."""
    max_waiting: int = 200
    """Jobs in the queue, of all visitors together."""
    max_requests_per_address_per_hour: int = 1000
    """Jobs that can be asked for from one network address within an hour."""

    max_text_bytes: int = 20_000
    """The longest configuration. A request, which holds more than that, can have four times as much."""
    max_orbit_heights: int = 100
    max_designs_per_height: int = 5_000_000
    """Of a grid search: combinations of planes, satellites per plane, phasing and inclination. All are in
    memory at once."""
    max_expected_minutes: float = 120.0
    """A search that will probably take longer than this on one processor (search_cost.py) is refused. One
    that takes longer than its job may last is stopped before, and shows what it has proven until then."""
    max_satellites: int = 5_000
    """In the largest constellation that is searched or simulated."""
    max_users_times_steps: int = 5_000_000
    """Of a simulation, or of one stage of a sampled search. All results are in memory at once."""
    max_simulation_work: int = 2_000_000_000
    """Time steps times satellites times what each satellite is compared with: users, ground stations and the
    satellites to which it may link."""

    @property
    def num_threads(self) -> int:
        """Processors for one job."""
        shared = max((os.cpu_count() or 2) - 1, 1) // max(self.num_workers, 1)
        return self.threads_per_job or max(shared, 1)

    @property
    def search_minutes(self) -> float:
        """How long a job may search. The rest of its time is for the pictures of what it has found.

        These are whole minutes, from two on, because this is the time that the pages name."""
        minutes = SHARE_FOR_SEARCH * self.max_minutes
        return float(math.floor(minutes)) if minutes >= 2 else minutes

    @property
    def minutes_to_finish(self) -> float:
        """A search that is expected to take no longer than this will finish, also on a busy machine."""
        return SHARE_THAT_IS_SURE * SHARE_FOR_SEARCH * self.max_minutes


def load_settings(path: Path | None = None, *, is_public: bool = False) -> ServerSettings:
    """Return the defaults, changed by the public settings if `is_public`, changed by the file at `path`.

    A ValueError names a wrong entry.
    """
    paths = [*([PUBLIC_SETTINGS] if is_public else []), *([path] if path else [])]
    changes = {}
    for one in paths:
        changes |= _read(one)
    return ServerSettings(**changes)


def _read(path: Path) -> dict[str, int | float | str]:
    with open(path, "rb") as file:
        table = tomllib.load(file)
    types = {field.name: type(field.default) for field in dataclasses.fields(ServerSettings)}
    for name, value in table.items():
        if name not in types:
            raise ValueError(f"{path}: unknown setting '{name}', known are: {', '.join(types)}")
        if name == "proxy_address":
            _check_address(value, f"{path}: {name}")
            continue
        if types[name] is str:
            if not isinstance(value, str):
                raise ValueError(f"{path}: {name} is {value!r}, expected a text")
            if name in ADDRESSES_OF_PAGES:
                _check_address_of_page(value, f"{path}: {name}")
            continue
        is_number = type(value) is types[name] or (types[name] is float and type(value) is int)
        if not is_number or not value >= 0:  # NaN is not
            raise ValueError(f"{path}: {name} is {value!r}, expected a number of 0 or more")
    return table


def _check_address_of_page(value: str, name: str) -> None:
    if value and not (urlsplit(value).scheme in ("https", "http") and urlsplit(value).netloc):
        raise ValueError(f"{name} is {value!r}, expected an address that begins with https://")


def _check_address(value: object, name: str) -> None:
    try:
        if value != "":
            ipaddress.ip_address(str(value))
    except ValueError as error:
        raise ValueError(f'{name} is {value!r}, expected one IP address such as "127.0.0.1"') from error

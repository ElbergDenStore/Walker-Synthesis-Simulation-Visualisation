"""The jobs of the website and who asked for them, in one SQLite file that survives a restart.

    store = JobStore(folder / "jobs.sqlite")
    job = store.ask(request, visitor="...")      # queued, or an equal job that exists already
    job = store.take_next()                      # a worker takes it: now running
    store.finish(job.id, "done")

The file (job_tables.py) says which visitors want which job. The same request by two people is one job with
two requests. A job that nobody wants any more is cancelled, and forgotten at once if it has not run.

Every method opens the file, does one transaction and closes it, so any thread may call it.
"""

import json
import secrets
import sqlite3
import time
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import asdict, dataclass
from pathlib import Path

from walkersim.web.job_tables import create_tables, job_from, transaction, waiting_in_order
from walkersim.web.job_types import Job, JobRequest, JobState
from walkersim.web.limits import Refusal, TooBusy

MAX_ATTEMPTS = 3
"""A job that was running when the server stopped is tried again, but not for ever: it may be the reason."""
OVER = "('done', 'failed', 'cancelled')"


@dataclass(frozen=True)
class StoredJob:
    """A job that is over, and the room that its files take."""

    id: str
    is_done: bool
    """False for a job that failed or was cancelled while it ran."""
    num_bytes: int


@dataclass(frozen=True)
class JobsNow:
    """The jobs that matter for how long somebody waits, all from the same moment."""

    running: list[Job]
    """The one that started first at the front."""
    waiting: list[Job]
    """In the order in which they will start, if nobody else comes."""
    finished: list[Job]
    """The newest jobs that ended well, to learn from them how long a job takes."""


@dataclass(frozen=True)
class QueueLimits:
    """How many jobs can wait. The names are those of the settings."""

    max_waiting: int = 200
    max_waiting_per_visitor: int = 20
    max_waiting_per_address: int = 200
    max_requests_per_address_per_hour: int = 1000


class JobStore:
    """The database of jobs."""

    def __init__(
        self,
        path: Path,
        *,
        program: str = "",
        limits: QueueLimits = QueueLimits(),
        clock: Callable[[], float] = time.time,
    ) -> None:
        """Open or create the file. `program` is the version of walkersim: results of another are not reused.
        A test gives its own `clock`."""
        self.path, self.program, self.clock = path, program, clock
        self.limits = limits
        create_tables(path)

    def ask(self, request: JobRequest, visitor: str, address: str = "") -> Job:
        """Queue a request and return its job, or the equal job that is there already.

        `address` is the name of the visitor's network address (addresses.py). Raises `TooBusy` if the queue,
        or the part of it that this visitor or this address may have, is full. A job that failed or was
        cancelled is not reused: asking again tries again.
        """
        fingerprint = request.fingerprint(self.program)
        with self._transaction() as database:
            row = _equal_job(database, fingerprint)
            if row is None:
                self._check_room(database, visitor, address)
                job_id = secrets.token_urlsafe(12)
                database.execute(
                    "INSERT INTO jobs (id, fingerprint, request, state, created_at) VALUES (?, ?, ?, ?, ?)",
                    [job_id, fingerprint, json.dumps(asdict(request)), "queued", self.clock()],
                )
                row = _row(database, job_id)
            if not _is_wanted_by(database, row["id"], visitor):
                self._check_hour(database, address)
                database.execute(
                    "INSERT INTO requests (job, visitor, asked_at, address) VALUES (?, ?, ?, ?)",
                    [row["id"], visitor, self.clock(), address],
                )
            return job_from(row)

    def get(self, job_id: str) -> Job | None:
        """Return a job, or None if there is none with this name."""
        with self._reading() as database:
            row = _row(database, job_id)
            return job_from(row) if row else None

    def find(self, request: JobRequest) -> Job | None:
        """Return the job that `ask` would return instead of a new one, or None if it would queue one."""
        with self._reading() as database:
            row = _equal_job(database, request.fingerprint(self.program))
            return job_from(row) if row else None

    def is_wanted_by(self, job_id: str, visitor: str) -> bool:
        """Return whether this visitor asked for the job."""
        with self._reading() as database:
            return _is_wanted_by(database, job_id, visitor)

    def withdraw(self, job_id: str, visitor: str) -> None:
        """Take back this visitor's request. If nobody else wants the job, one that waits is forgotten; one
        that runs is cancelled, and its worker sees that and stops it."""
        with self._transaction() as database:
            row = _row(database, job_id)
            query = "DELETE FROM requests WHERE job = ? AND visitor = ?"
            is_theirs = row is not None and not job_from(row).is_over
            if not is_theirs or database.execute(query, [job_id, visitor]).rowcount == 0:
                raise Refusal("Only a job of your own that has not finished can be cancelled.")
            others = database.execute("SELECT COUNT(*) FROM requests WHERE job = ?", [job_id]).fetchone()[0]
            if others == 0 and row["state"] == "queued":
                database.execute("DELETE FROM jobs WHERE id = ?", [job_id])
            elif others == 0:
                database.execute(
                    "UPDATE jobs SET state = 'cancelled', finished_at = ? WHERE id = ?",
                    [self.clock(), job_id],
                )

    def take_next(self) -> Job | None:
        """Mark the job whose turn it is as running and return it, or None if nothing waits."""
        with self._transaction() as database:
            order = waiting_in_order(database)
            if not order:
                return None
            database.execute(
                "UPDATE jobs SET state = 'running', started_at = ?, num_attempts = num_attempts + 1 "
                "WHERE id = ?",
                [self.clock(), order[0]],
            )
            return job_from(_row(database, order[0]))

    def finish(self, job_id: str, state: JobState, message: str = "") -> None:
        """Record how a running job ended. One that was cancelled meanwhile stays cancelled."""
        with self._transaction() as database:
            database.execute(
                "UPDATE jobs SET state = ?, finished_at = ?, message = ? WHERE id = ? AND state = 'running'",
                [state, self.clock(), message, job_id],
            )

    def give_back(self, job_id: str) -> None:
        """Queue a running job again in its old place, because the server stops. That is no failed attempt."""
        with self._transaction() as database:
            database.execute(
                "UPDATE jobs SET state = 'queued', started_at = NULL, num_attempts = num_attempts - 1 "
                "WHERE id = ? AND state = 'running'",
                [job_id],
            )

    def queue_interrupted_again(self) -> None:
        """Call when the server starts: what was running when it stopped waits again, in its old place."""
        with self._transaction() as database:
            database.execute(
                "UPDATE jobs SET state = 'failed', finished_at = ?, message = ? "
                "WHERE state = 'running' AND num_attempts >= ?",
                [
                    self.clock(),
                    "The server stopped each time this ran, so it is not tried again.",
                    MAX_ATTEMPTS,
                ],
            )
            database.execute("UPDATE jobs SET state = 'queued', started_at = NULL WHERE state = 'running'")

    def now(self, num_finished: int = 500) -> JobsNow:
        """Return what runs, what waits, and the newest `num_finished` jobs that ended well."""
        with self._reading() as database:
            queued = {row["id"]: job_from(row) for row in _in_state(database, "queued", "created_at")}
            done = _in_state(database, "done", "finished_at DESC", num_finished)
            return JobsNow(
                running=[job_from(row) for row in _in_state(database, "running", "started_at")],
                waiting=[queued[job_id] for job_id in waiting_in_order(database)],
                finished=[job_from(row) for row in done],
            )

    def of_visitor(self, visitor: str, num_newest: int = 100) -> list[Job]:
        """Return the jobs that a visitor asked for last, the newest request first."""
        with self._reading() as database:
            rows = database.execute(
                "SELECT jobs.* FROM jobs JOIN requests ON requests.job = jobs.id WHERE visitor = ? "
                "ORDER BY asked_at DESC, jobs.rowid DESC LIMIT ?",
                [visitor, num_newest],
            )
            return [job_from(row) for row in rows]

    def record_size(self, job_id: str, num_bytes: int) -> None:
        """Note how much room the files of a job take."""
        with self._transaction() as database:
            database.execute("UPDATE jobs SET num_bytes = ? WHERE id = ?", [num_bytes, job_id])

    def stored(self) -> list[StoredJob]:
        """Return the jobs that are over, the one that ended last at the front."""
        with self._reading() as database:
            rows = database.execute(
                f"SELECT id, state, num_bytes FROM jobs WHERE state IN {OVER} "
                "ORDER BY finished_at DESC, rowid DESC"
            )
            return [StoredJob(row["id"], row["state"] == "done", row["num_bytes"]) for row in rows]

    def forget(self, job_ids: Iterable[str]) -> None:
        """Delete jobs that are over."""
        with self._transaction() as database:
            database.executemany(
                f"DELETE FROM jobs WHERE id = ? AND state IN {OVER}", [[job_id] for job_id in job_ids]
            )

    def _check_room(self, database: sqlite3.Connection, visitor: str, address: str) -> None:
        """Refuse a new job if too many wait already."""
        num_waiting = _count(database, "SELECT COUNT(*) FROM jobs WHERE state = 'queued'")
        if num_waiting >= self.limits.max_waiting:
            raise TooBusy(f"The queue is full: {num_waiting} jobs are waiting. Please try again later.")
        waiting = (
            "SELECT COUNT(DISTINCT job) FROM requests JOIN jobs ON jobs.id = job WHERE state = 'queued' "
        )
        num_own = _count(database, waiting + "AND visitor = ?", visitor)
        if num_own >= self.limits.max_waiting_per_visitor:
            raise TooBusy(f"You have {num_own} jobs waiting, which is the most. Cancel one, or wait for one.")
        num_from_there = _count(database, waiting + "AND address = ?", address)
        if num_from_there >= self.limits.max_waiting_per_address:
            raise TooBusy(
                f"{num_from_there} jobs that were asked for from your internet connection are waiting, which "
                "is the most. Please try again when one of them has started."
            )

    def _check_hour(self, database: sqlite3.Connection, address: str) -> None:
        """Refuse a request if too many came from its address lately. Requests for jobs that exist count too:
        each is a row in the file."""
        query = "SELECT COUNT(*) FROM requests WHERE address = ? AND asked_at > ?"
        num_lately = _count(database, query, address, self.clock() - 3600)
        if num_lately >= self.limits.max_requests_per_address_per_hour:
            raise TooBusy(
                f"{num_lately} jobs were asked for from your internet connection within an hour, which is "
                "the most. Please try again later."
            )

    def _transaction(self) -> AbstractContextManager[sqlite3.Connection]:
        return transaction(self.path, changes=True)

    def _reading(self) -> AbstractContextManager[sqlite3.Connection]:
        return transaction(self.path, changes=False)


def _row(database: sqlite3.Connection, job_id: str) -> sqlite3.Row | None:
    return database.execute("SELECT * FROM jobs WHERE id = ?", [job_id]).fetchone()


def _equal_job(database: sqlite3.Connection, fingerprint: str) -> sqlite3.Row | None:
    query = "SELECT * FROM jobs WHERE fingerprint = ? AND state IN ('queued', 'running', 'done')"
    return database.execute(query, [fingerprint]).fetchone()


def _in_state(
    database: sqlite3.Connection, state: JobState, order: str, num_most: int = -1
) -> Iterable[sqlite3.Row]:
    """Return the rows of the jobs in a state. `order` is SQL; -1 is no limit."""
    query = f"SELECT * FROM jobs WHERE state = ? ORDER BY {order} LIMIT ?"
    return database.execute(query, [state, num_most])


def _is_wanted_by(database: sqlite3.Connection, job_id: str, visitor: str) -> bool:
    query = "SELECT COUNT(*) FROM requests WHERE job = ? AND visitor = ?"
    return _count(database, query, job_id, visitor) > 0


def _count(database: sqlite3.Connection, query: str, *values: object) -> int:
    return database.execute(query, values).fetchone()[0]

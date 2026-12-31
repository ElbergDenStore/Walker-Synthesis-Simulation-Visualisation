"""The jobs of the website and who asked for them, in one SQLite file that survives a restart.

    store = JobStore(folder / "jobs.sqlite")
    job = store.ask(request, visitor="...")      # queued, or an equal job that exists already
    job = store.take_next()                      # a worker takes it: now running
    store.finish(job.id, "done")

Two tables: `jobs`, and `requests`, which says which visitors want which job. The same request by two people is
one job with two requests. A job that nobody wants any more is cancelled.

Every method opens the file, does one transaction and closes it, so any thread may call it.
"""

import hashlib
import json
import secrets
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Literal

from walkersim.web.limits import Refusal, TooBusy
from walkersim.web.queue_order import VisitorHistory, WaitingRequest, service_order

JobKind = Literal["search", "simulation", "explanation"]
JobState = Literal["queued", "running", "done", "failed", "cancelled"]

MAX_ATTEMPTS = 3
"""A job that was running when the server stopped is tried again, but not for ever: it may be the reason."""


@dataclass(frozen=True)
class DesignChoice:
    """One constellation of a search, for the question why it does not cover the region."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float | None
    """None for a Walker Star, which has none to choose."""


@dataclass(frozen=True)
class JobRequest:
    """What a visitor asks for. It holds nothing that has not been checked (limits.py)."""

    kind: JobKind
    configuration: str
    """Of the search or the simulation, as TOML."""
    work: float = 1.0
    """How much there is to do, see `limits.CheckedConfiguration`."""
    family: str = ""
    """Jobs of one family take about as long if their work is about the same, for example "search delta"."""
    place: str | None = None
    """The name of the place that was chosen from the list, for titles and for the view of the globe."""
    design: DesignChoice | None = None
    """For an explanation."""

    def fingerprint(self, program: str) -> str:
        """Return the same text for the same request to the same version of the program."""
        content = json.dumps([program, asdict(self)], sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()


@dataclass(frozen=True)
class Job:
    """A request with what became of it. Times are seconds since 1970."""

    id: str
    """Random, so that only those who were given a job's address can open it."""
    request: JobRequest
    state: JobState
    created_at: float
    started_at: float | None
    finished_at: float | None
    num_attempts: int
    message: str
    """Why it failed, for the visitor."""

    @property
    def is_over(self) -> bool:
        """Whether nothing will change any more."""
        return self.state in ("done", "failed", "cancelled")


TABLES = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    request TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL,
    num_attempts INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS jobs_by_fingerprint ON jobs (fingerprint);
CREATE INDEX IF NOT EXISTS jobs_by_state ON jobs (state);
CREATE TABLE IF NOT EXISTS requests (
    job TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    visitor TEXT NOT NULL,
    asked_at REAL NOT NULL,
    PRIMARY KEY (job, visitor)
);
CREATE INDEX IF NOT EXISTS requests_by_visitor ON requests (visitor);
"""


class JobStore:
    """The database of jobs."""

    def __init__(
        self,
        path: Path,
        *,
        program: str = "",
        max_waiting: int = 200,
        max_waiting_per_visitor: int = 20,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """Open or create the file. `program` is the version of walkersim: results of another are not reused.
        A test gives its own `clock`."""
        self.path, self.program, self.clock = path, program, clock
        self.max_waiting, self.max_waiting_per_visitor = max_waiting, max_waiting_per_visitor
        with self._transaction() as database:
            database.executescript(TABLES)

    def ask(self, request: JobRequest, visitor: str) -> Job:
        """Queue a request and return its job, or the equal job that is there already.

        Raises `TooBusy` if the queue, or this visitor's part of it, is full. A job that failed or was
        cancelled is not reused: asking again tries again.
        """
        fingerprint = request.fingerprint(self.program)
        with self._transaction() as database:
            row = database.execute(
                "SELECT * FROM jobs WHERE fingerprint = ? AND state IN ('queued', 'running', 'done')",
                [fingerprint],
            ).fetchone()
            if row is None:
                self._check_room(database, visitor)
                job_id = secrets.token_urlsafe(12)
                database.execute(
                    "INSERT INTO jobs (id, fingerprint, request, state, created_at) VALUES (?, ?, ?, ?, ?)",
                    [job_id, fingerprint, json.dumps(asdict(request)), "queued", self.clock()],
                )
                row = _row(database, job_id)
            database.execute(
                "INSERT OR IGNORE INTO requests VALUES (?, ?, ?)", [row["id"], visitor, self.clock()]
            )
            return _job(row)

    def get(self, job_id: str) -> Job | None:
        """Return a job, or None if there is none with this name."""
        with self._transaction() as database:
            row = _row(database, job_id)
            return _job(row) if row else None

    def is_wanted_by(self, job_id: str, visitor: str) -> bool:
        """Return whether this visitor asked for the job."""
        with self._transaction() as database:
            query = "SELECT 1 FROM requests WHERE job = ? AND visitor = ?"
            return database.execute(query, [job_id, visitor]).fetchone() is not None

    def withdraw(self, job_id: str, visitor: str) -> None:
        """Take back this visitor's request. A job that nobody else wants is cancelled; the worker that runs
        it sees that and stops it."""
        with self._transaction() as database:
            row = _row(database, job_id)
            query = "DELETE FROM requests WHERE job = ? AND visitor = ?"
            is_theirs = row is not None and not _job(row).is_over
            if not is_theirs or database.execute(query, [job_id, visitor]).rowcount == 0:
                raise Refusal("Only a job of your own that has not finished can be cancelled.")
            others = database.execute("SELECT COUNT(*) FROM requests WHERE job = ?", [job_id]).fetchone()[0]
            if others == 0:
                database.execute(
                    "UPDATE jobs SET state = 'cancelled', finished_at = ? WHERE id = ?",
                    [self.clock(), job_id],
                )

    def take_next(self) -> Job | None:
        """Mark the job whose turn it is as running and return it, or None if nothing waits."""
        with self._transaction() as database:
            order = _order(database)
            if not order:
                return None
            database.execute(
                "UPDATE jobs SET state = 'running', started_at = ?, num_attempts = num_attempts + 1 "
                "WHERE id = ?",
                [self.clock(), order[0]],
            )
            return _job(_row(database, order[0]))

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
                [self.clock(), "The server stopped each time this ran, so it is not tried again.", MAX_ATTEMPTS],
            )
            database.execute("UPDATE jobs SET state = 'queued', started_at = NULL WHERE state = 'running'")

    def waiting(self) -> list[Job]:
        """Return the queued jobs in the order in which they will start, if nobody else comes."""
        with self._transaction() as database:
            return [_job(_row(database, job_id)) for job_id in _order(database)]

    def running(self) -> list[Job]:
        """Return the running jobs, the one that started first at the front."""
        with self._transaction() as database:
            rows = database.execute("SELECT * FROM jobs WHERE state = 'running' ORDER BY started_at")
            return [_job(row) for row in rows]

    def of_visitor(self, visitor: str) -> list[Job]:
        """Return all jobs that a visitor asked for, the newest request first."""
        with self._transaction() as database:
            rows = database.execute(
                "SELECT jobs.* FROM jobs JOIN requests ON requests.job = jobs.id WHERE visitor = ? "
                "ORDER BY asked_at DESC, jobs.rowid DESC",
                [visitor],
            )
            return [_job(row) for row in rows]

    def finished(self, num_newest: int = 500) -> list[Job]:
        """Return the newest jobs that ended well, to learn from them how long a job takes."""
        with self._transaction() as database:
            rows = database.execute(
                "SELECT * FROM jobs WHERE state = 'done' ORDER BY finished_at DESC LIMIT ?", [num_newest]
            )
            return [_job(row) for row in rows]

    def forget_oldest(self, num_kept: int) -> list[str]:
        """Delete the oldest jobs that are over, beyond `num_kept`, and return their names."""
        with self._transaction() as database:
            rows = database.execute(
                "SELECT id FROM jobs WHERE state IN ('done', 'failed', 'cancelled') "
                "ORDER BY finished_at DESC LIMIT -1 OFFSET ?",
                [num_kept],
            )
            job_ids = [row["id"] for row in rows]
            database.executemany("DELETE FROM jobs WHERE id = ?", [[job_id] for job_id in job_ids])
            return job_ids

    def _check_room(self, database: sqlite3.Connection, visitor: str) -> None:
        num_waiting = database.execute("SELECT COUNT(*) FROM jobs WHERE state = 'queued'").fetchone()[0]
        if num_waiting >= self.max_waiting:
            raise TooBusy(f"The queue is full: {num_waiting} jobs are waiting. Please try again later.")
        num_own = database.execute(
            "SELECT COUNT(*) FROM jobs JOIN requests ON requests.job = jobs.id "
            "WHERE state = 'queued' AND visitor = ?",
            [visitor],
        ).fetchone()[0]
        if num_own >= self.max_waiting_per_visitor:
            raise TooBusy(f"You have {num_own} jobs waiting, which is the most. Cancel one, or wait for one.")

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        """Open the file for one piece of work, which happens as a whole or not at all."""
        database = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        database.row_factory = sqlite3.Row
        try:
            database.execute("PRAGMA foreign_keys = ON")
            database.execute("BEGIN IMMEDIATE")
            yield database
            if database.in_transaction:  # `executescript` ends the transaction itself
                database.execute("COMMIT")
        except BaseException:
            if database.in_transaction:
                database.execute("ROLLBACK")
            raise
        finally:
            database.close()


def _row(database: sqlite3.Connection, job_id: str) -> sqlite3.Row | None:
    return database.execute("SELECT * FROM jobs WHERE id = ?", [job_id]).fetchone()


def _job(row: sqlite3.Row) -> Job:
    values = {name: row[name] for name in row.keys() if name != "fingerprint"}
    request = JobRequest(**json.loads(values["request"]))
    if request.design is not None:
        request = replace(request, design=DesignChoice(**request.design))
    return Job(**{**values, "request": request})


def _order(database: sqlite3.Connection) -> list[str]:
    """Return the names of the queued jobs in the order in which they are served."""
    waiting = [
        WaitingRequest(row["job"], row["visitor"], row["asked_at"])
        for row in database.execute(
            "SELECT job, visitor, asked_at FROM requests JOIN jobs ON jobs.id = job "
            "WHERE state = 'queued' ORDER BY asked_at, requests.rowid"
        )
    ]
    histories = {
        row["visitor"]: VisitorHistory(row["num_running"], row["last_finished_at"] or 0.0)
        for row in database.execute(
            "SELECT visitor, SUM(state = 'running') AS num_running, MAX(finished_at) AS last_finished_at "
            "FROM requests JOIN jobs ON jobs.id = job "
            "WHERE visitor IN (SELECT visitor FROM requests JOIN jobs ON jobs.id = job WHERE state = 'queued') "
            "GROUP BY visitor"
        )
    }
    return service_order(waiting, histories)

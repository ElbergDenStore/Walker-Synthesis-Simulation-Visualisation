"""The database file of the jobs: its two tables, how it is opened, and how rows become jobs.

`jobs` holds the jobs, and `requests` says who wants which of them, and from which network address (as a name
without meaning, addresses.py).
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import fields
from pathlib import Path
from typing import Any

from walkersim.web.job_types import DesignChoice, Job, JobRequest
from walkersim.web.queue_order import History, WaitingRequest, service_order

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
    message TEXT NOT NULL DEFAULT '',
    num_bytes INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS jobs_by_fingerprint ON jobs (fingerprint);
CREATE INDEX IF NOT EXISTS jobs_by_state ON jobs (state);
CREATE TABLE IF NOT EXISTS requests (
    job TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    visitor TEXT NOT NULL,
    asked_at REAL NOT NULL,
    address TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (job, visitor)
);
CREATE INDEX IF NOT EXISTS requests_by_visitor ON requests (visitor);
"""
ADDED_LATER = {
    ("jobs", "num_bytes"): "INTEGER NOT NULL DEFAULT 0",
    ("requests", "address"): "TEXT NOT NULL DEFAULT ''",
}
"""Columns that a file from an older version of the program does not have yet."""
NOT_IN_JOB = ("fingerprint", "num_bytes")


def create_tables(path: Path) -> None:
    """Make the file, or bring an older one up to date."""
    database = sqlite3.connect(path, timeout=30)
    try:
        database.execute("PRAGMA journal_mode = WAL")  # who reads does not wait for who writes
        database.executescript(TABLES)
        for (table, column), kind in ADDED_LATER.items():
            columns = [row[1] for row in database.execute(f"PRAGMA table_info({table})")]
            if column not in columns:
                database.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        database.execute("CREATE INDEX IF NOT EXISTS requests_by_address ON requests (address)")
        database.commit()
    finally:
        database.close()


@contextmanager
def transaction(path: Path, *, changes: bool) -> Iterator[sqlite3.Connection]:
    """Open the file for one piece of work, which happens as a whole or not at all.

    Without `changes` it only reads: it sees one state of the file, and waits for nobody.
    """
    database = sqlite3.connect(path, timeout=30, isolation_level=None)
    database.row_factory = sqlite3.Row
    try:
        database.execute("PRAGMA foreign_keys = ON")
        database.execute("BEGIN IMMEDIATE" if changes else "BEGIN")
        yield database
        database.execute("COMMIT")
    except BaseException:
        if database.in_transaction:
            database.execute("ROLLBACK")
        raise
    finally:
        database.close()


def job_from(row: sqlite3.Row) -> Job:
    """Return the job in a row of `jobs`."""
    values = {name: row[name] for name in row.keys() if name not in NOT_IN_JOB}
    request = _request_from(json.loads(values["request"]))
    return Job(**{**values, "request": request})


def _request_from(values: dict[str, Any]) -> JobRequest:
    """Return a request as it was stored. An older version of the program stored one place, or None, and what
    this one does not know."""
    if "place" in values:
        place = values.pop("place")
        values["places"] = [place] if place else []
    known = {field.name for field in fields(JobRequest)}
    if any(value is not None for name, value in values.items() if name not in known):
        values["is_outdated"] = True
    values = {name: value for name, value in values.items() if name in known}
    design = values["design"] and DesignChoice(**values["design"])
    return JobRequest(**{**values, "places": tuple(values["places"]), "design": design})


def waiting_in_order(database: sqlite3.Connection) -> list[str]:
    """Return the names of the queued jobs in the order in which they are served."""
    waiting = [
        WaitingRequest(row["job"], row["visitor"], row["asked_at"], row["address"])
        for row in database.execute(
            "SELECT job, visitor, asked_at, address FROM requests JOIN jobs ON jobs.id = job "
            "WHERE state = 'queued' ORDER BY asked_at, requests.rowid"
        )
    ]
    if not waiting:
        return []
    return service_order(waiting, _histories(database, "visitor"), _histories(database, "address"))


def _histories(database: sqlite3.Connection, column: str) -> dict[str, History]:
    """Return what everybody who waits has had so far, by their `visitor` or `address`."""
    rows = database.execute(
        f"SELECT {column}, SUM(state = 'running') AS num_running, MAX(finished_at) AS last_finished_at "
        "FROM requests JOIN jobs ON jobs.id = job "
        f"WHERE {column} IN "
        f"(SELECT {column} FROM requests JOIN jobs ON jobs.id = job WHERE state = 'queued') "
        f"GROUP BY {column}"
    )
    return {row[column]: History(row["num_running"], row["last_finished_at"] or 0.0) for row in rows}

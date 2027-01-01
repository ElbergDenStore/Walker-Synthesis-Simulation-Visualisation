"""Writes and reads the tables in `data/real_constellations/`: CSV, each below lines that say what it is."""

import csv
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from walkersim.provenance import git_state

Row = Mapping[str, Any]


def write_rows(path: Path, rows: Sequence[Row], about: str) -> Path:
    """Write dictionaries with the same keys as a table. `about` says in a sentence what one row is.

    Without any rows only the lines above a table are written, and `read_rows` returns an empty list.
    """
    git = git_state()
    changes = ", with uncommitted changes" if git["dirty"] else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write(f"# {about}\n# Commit: {git['commit']}{changes}\n")
        if rows:
            writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    return path


def read_rows(path: Path) -> list[dict[str, str]]:
    """Return the rows of a table as text by column name."""
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(line for line in file if not line.startswith("#")))

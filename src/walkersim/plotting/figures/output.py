"""What every figure and table records about how it was made."""

import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from walkersim.plotting.stated_design import PrintedDesign
from walkersim.provenance import git_state


def figure_command(name: str, **options: Any) -> str:
    """Return the command line that makes a figure again, for example with `orbit_height_km=1000`.

    An option whose value is None was not given and is left out.
    """
    words = ["walkersim", "figure", name]
    for option, value in options.items():
        if value is not None:
            words += [
                f"--{option.lower().replace('_', '-')}",
                np.format_float_positional(value, trim="-") if isinstance(value, float) else str(value),
            ]
    return shlex.join(words)


def write_table(
    path: Path, latex: str, *, command: str, notes: str, designs: Sequence[PrintedDesign] = ()
) -> Path:
    """Write a LaTeX table to `path`, below comment lines that say how it was made, and return the path.

    A PNG has its sidecar for this (`save_figure`); a table can carry it in itself. `designs` are the
    constellations that the table states; each gets a comment line with its margin.
    """
    git = git_state()
    changes = ", with uncommitted changes" if git["dirty"] else ""
    header = f"% Made by: {command}\n% Commit: {git['commit']}{changes}\n% {notes}\n"
    header += "".join(f"% {design.record}\n" for design in designs)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + latex.strip() + "\n", encoding="utf-8")
    return path

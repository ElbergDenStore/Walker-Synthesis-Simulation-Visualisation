"""`walkersim real-constellations`: write the tables in `data/real_constellations/` from downloaded element
sets.

    python3 tools/fetch_orbit_history.py all runs/orbit_history
    walkersim real-constellations runs/orbit_history --output data/real_constellations

The first command downloads; this one does not use the network.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from walkersim.orbit_history.synchronising_table import write_synchronising
from walkersim.orbit_history.today_tables import write_today
from walkersim.orbit_history.year_tables import write_year


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command with the arguments after its name."""
    parser = argparse.ArgumentParser(
        prog="walkersim real-constellations",
        description="Measure how real constellations held together, from published element sets. Takes about "
        "two minutes.",
    )
    parser.add_argument("folder", type=Path, help="what tools/fetch_orbit_history.py has downloaded into")
    parser.add_argument("--output", type=Path, required=True, metavar="DIR", help="folder for the tables")
    parser.add_argument(
        "--only", choices=("today", "year", "synchronising"), help="only these tables instead of all"
    )
    options = parser.parse_args(argv)
    paths: list[Path] = []
    try:
        if options.only in (None, "today"):
            paths += write_today(options.folder, options.output)
        if options.only in (None, "year"):
            paths += write_year(options.folder / "series", options.folder / "SW-All.csv", options.output)
        if options.only in (None, "synchronising"):
            paths.append(write_synchronising(options.output))
    except FileNotFoundError as error:
        print(f"walkersim real-constellations: {error}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0

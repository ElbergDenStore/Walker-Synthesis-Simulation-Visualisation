"""`walkersim real-constellations`: write the tables in `data/real_constellations/` from downloaded element
sets.

    python3 tools/fetch_orbit_history.py all runs/orbit_history
    walkersim real-constellations runs/orbit_history --output data/real_constellations

    walkersim real-constellations runs/orbit_history --only regional --output data/real_regional

The first command downloads; the others do not use the network. The last one writes the tables behind
docs/real_regional_constellations.md, which are made only when they are asked for.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from walkersim.orbit_history.matching_tables import write_matching
from walkersim.orbit_history.region_tables import write_regions
from walkersim.orbit_history.regional_tables import write_regional
from walkersim.orbit_history.synchronising_table import write_synchronising
from walkersim.orbit_history.today_tables import write_today
from walkersim.orbit_history.year_tables import write_year


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command with the arguments after its name."""
    parser = argparse.ArgumentParser(
        prog="walkersim real-constellations",
        description="Measure how real constellations held together, from published element sets. Takes about "
        "four minutes. The tables of `--only calculated` need nothing downloaded.",
    )
    parser.add_argument("folder", type=Path, help="what tools/fetch_orbit_history.py has downloaded into")
    parser.add_argument("--output", type=Path, required=True, metavar="DIR", help="folder for the tables")
    parser.add_argument(
        "--only",
        choices=("today", "year", "calculated", "regional"),
        help="only these tables. Without it all but 'regional', which has a folder of its own: systems for a "
        "region, and orbits held in step with the Earth, the Sun or each other",
    )
    options = parser.parse_args(argv)
    paths: list[Path] = []
    try:
        if options.only in (None, "today"):
            paths += write_today(options.folder, options.output)
        if options.only in (None, "year"):
            paths += write_year(options.folder / "series", options.folder / "SW-All.csv", options.output)
        if options.only in (None, "calculated"):
            paths += [write_synchronising(options.output), *write_matching(options.output)]
            paths += write_regions(options.output)
        if options.only == "regional":
            paths += write_regional(options.folder, options.output)
    except FileNotFoundError as error:
        print(f"walkersim real-constellations: {error}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0

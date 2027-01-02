"""The questions that begin from an answer in `fewest.csv`: how round may the ellipse be, and would one
satellite fewer do in irregular places?"""

from collections.abc import Mapping

from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional_ellipses.gentlest import gentlest_design
from walkersim.synthesis.regional_ellipses.irregular import best_arrangement
from walkersim.synthesis.regional_ellipses.questions import KINDS
from walkersim.synthesis.regional_ellipses.tables import (
    constellation_of,
    design_columns,
    region_columns,
    region_of,
)

KIND_NAMED = {str(kind): kind for kind in KINDS}


def gentlest_rows(known: Mapping[str, str]) -> list[Row]:
    """Return the roundest design with as many satellites as in this row of `fewest.csv`, or none if it is
    that."""
    region, num_sats = region_of(known), int(known["num_sats"])
    design = gentlest_design(KIND_NAMED[known["orbit"]], region, num_sats, float(known["eccentricity"]))
    row = _question_columns(known) | {
        "num_sats": num_sats,
        "walker": "" if design is None else str(design.layout),
        **design_columns(design and design.constellation, design and design.lowest, region),
    }
    return [row]


def irregular_rows(known: Mapping[str, str]) -> list[Row]:
    """Return the best irregular arrangement found of one satellite fewer than in this row of `fewest.csv`,
    and as long as that serves, of one fewer again. It ends above one satellite, for which there is only one
    arrangement."""
    region, track = region_of(known), constellation_of(known).ellipse.track
    rows = []
    for num_sats in range(int(known["num_sats"]) - 1, 1, -1):
        constellation, lowest = best_arrangement(track, float(known["inclination_deg"]), num_sats, region)
        serves = lowest.proven_deg >= region.min_elevation_deg
        rows.append(
            _question_columns(known)
            | {"num_sats": num_sats, "serves": serves}
            | design_columns(constellation, lowest, region)
        )
        if not serves:
            break
    return rows


def _question_columns(known: Mapping[str, str]) -> Row:
    return region_columns(known["region"], region_of(known)) | {"orbit": known["orbit"]}

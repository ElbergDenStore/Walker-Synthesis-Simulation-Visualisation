"""The stored designs left alone for a year, flown in two ways, for `left_alone.csv`.

The designs are flown together in groups, because the integration then takes hardly longer than for one of
them.
"""

from collections.abc import Iterator, Mapping, Sequence
from itertools import groupby

from walkersim.exact_coverage.ellipse_check import EllipseConstellation
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional_ellipses.flown import (
    DAYS_BETWEEN_LOOKS,
    LAST_DAY,
    YearAlone,
    looks_of_a_year,
    sgp4_has_the_resonance,
    sgp4_of,
    sum_up,
)
from walkersim.synthesis.regional_ellipses.integrated import fly
from walkersim.synthesis.regional_ellipses.tables import constellation_of, region_columns, region_of

MOST_SATS_TOGETHER = 150

Stored = Mapping[str, str]


def groups(rows: Sequence[Stored]) -> Iterator[list[Stored]]:
    """Give the rows that have a design in groups of one kind of orbit. Rows of the same design stay
    together."""
    with_design = sorted(
        (row for row in rows if row["nodes_deg"]), key=lambda row: (row["orbit"], _design(row))
    )
    for _, of_kind in groupby(with_design, key=lambda row: row["orbit"]):
        group: list[Stored] = []
        num_sats = 0
        for _, same in groupby(of_kind, key=_design):
            of_design = list(same)
            num_more = len(of_design[0]["nodes_deg"].split())
            if group and num_sats + num_more > MOST_SATS_TOGETHER:
                yield group
                group, num_sats = [], 0
            group += of_design
            num_sats += num_more
        yield group


def left_alone_rows(group: Sequence[Stored]) -> list[Row]:
    """Fly the designs of one group and return a row for each of its rows."""
    designs = {_design(row): (constellation_of(row), region_of(row)) for row in group}
    flights = fly([constellation for constellation, _ in designs.values()], LAST_DAY, DAYS_BETWEEN_LOOKS)
    seen = {}
    for (design, (constellation, region)), flight in zip(designs.items(), flights, strict=True):
        by_sgp4 = looks_of_a_year(sgp4_of(constellation), constellation, region)
        seen[design] = (looks_of_a_year(flight, constellation, region), by_sgp4)
    rows = []
    for row in group:
        min_elevation_deg = float(row["min_elevation_deg"])
        integrated, by_sgp4 = (sum_up(looks, min_elevation_deg) for looks in seen[_design(row)])
        rows.append(
            {"table": row["table"]}
            | region_columns(row["region"], region_of(row))
            | {
                "orbit": row["orbit"],
                "num_sats": row["num_sats"],
                "always_above_deg": row["always_above_deg"],
            }
            | _columns("", integrated)
            | {"sgp4_has_the_resonance": _resonance(designs[_design(row)][0])}
            | _columns("sgp4_", by_sgp4)
        )
    return rows


def _resonance(constellation: EllipseConstellation) -> bool:
    return sgp4_has_the_resonance(constellation.ellipse)


def _columns(prefix: str, seen: YearAlone) -> Row:
    return {
        f"{prefix}first_deg": round(seen.at_first_deg, 2),
        f"{prefix}month_deg": round(seen.after_month_deg, 2),
        f"{prefix}year_deg": round(seen.after_year_deg, 2),
        f"{prefix}lowest_height_km": round(seen.lowest_height_km),
        f"{prefix}lost_day": "" if seen.lost_day is None else seen.lost_day,
        f"{prefix}first_gap_day": "" if seen.first_gap_day is None else seen.first_gap_day,
    }


def _design(row: Stored) -> tuple[str, ...]:
    """What makes two rows the same constellation over the same region."""
    return tuple(
        row[name]
        for name in (
            *("region", "nodes_deg", "mean_anomalies_deg"),
            *("eccentricity", "inclination_deg", "argument_of_perigee_deg"),
        )
    )

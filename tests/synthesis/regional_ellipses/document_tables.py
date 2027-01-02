"""The tables of docs/regional_ellipses.md, made from the files in `data/regional_ellipses/`.

A test compares them with the document. After a table was made again, this prints what the document has to
say:

    uv run python -m tests.synthesis.regional_ellipses.document_tables
"""

from collections.abc import Callable, Iterable

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import TABLES

Row = dict[str, str]

KINDS_IN_DOCUMENT = {
    "GEO": "geostationary",
    "24 h circle": "24 h, circle",
    "12 h circle": "12 h, circle",
    "6 h circle": "6 h, circle",
    "24 h ellipse": "24 h, still apogee",
    "16 h ellipse": "16 h, still apogee",
    "12 h ellipse": "12 h, still apogee",
    "8 h ellipse": "8 h, still apogee",
    "24 h ellipse, apogee held": "24 h, held apogee",
    "12 h ellipse, apogee held": "12 h, held apogee",
}
NAMES = {
    "geostationary": "Geostationary",
    **{
        f"{hours} h, {shape}": f"{hours} h {words}"
        for shape, words in (
            ("circle", "circle"),
            ("still apogee", "ellipse, apogee stays"),
            ("held apogee", "ellipse, apogee held"),
        )
        for hours in (24, 16, 12, 8, 6, 4, 3)
    },
}
LEAST_TO_SPARE_deg = 0.3
NORDIC = "Nordic countries to the Pole"
COSTS = (
    ("fewest", NORDIC, "20.0", "24 h, still apogee", "24 h ellipse, highest"),
    ("gentlest", NORDIC, "20.0", "24 h, still apogee", "24 h ellipse, roundest"),
    ("gentlest", NORDIC, "20.0", "16 h, still apogee", "16 h ellipse, roundest"),
    ("fewest", NORDIC, "20.0", "12 h, still apogee", "12 h ellipse, highest"),
    ("fewest", NORDIC, "20.0", "24 h, circle", "24 h circle"),
    ("fewest", NORDIC, "20.0", "12 h, circle", "12 h circle"),
    ("fewest", NORDIC, "20.0", "6 h, circle", "6 h circle"),
    ("fewest", "Denmark", "20.0", "geostationary", "Geostationary"),
    ("gentlest", "Denmark", "40.0", "24 h, still apogee", "24 h ellipse, roundest"),
    ("fewest", "Denmark", "40.0", "24 h, circle", "24 h circle"),
    ("fewest", "Denmark", "60.0", "24 h, still apogee", "24 h ellipse, highest"),
    ("fewest", "New Zealand", "40.0", "24 h, held apogee", "24 h ellipse, apogee held"),
    ("fewest", "New Zealand", "40.0", "24 h, circle", "24 h circle"),
    ("fewest", "New Zealand", "40.0", "12 h, circle", "12 h circle"),
)


def rows_of(table: str) -> list[Row]:
    """Return the rows of one file."""
    return read_rows(TABLES / f"{table}.csv")


def markdown(header: Iterable[str], rows: Iterable[Iterable[object]]) -> str:
    """Return a table as the document writes it."""
    header = list(header)
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join([*lines, *("| " + " | ".join(map(str, row)) + " |" for row in rows)])


def regions() -> str:
    """The boxes that are served."""
    first = {row["region"]: row for row in rows_of("fewest")}
    return markdown(
        ("Region", "Latitudes", "Longitudes"),
        ((name, _span(row, "south", "north"), _span(row, "west", "east")) for name, row in first.items()),
    )


def _span(row: Row, first: str, last: str) -> str:
    letters = {"south": "NS", "north": "NS", "west": "EW", "east": "EW"}
    ends = [
        f"{abs(float(row[f'{end}_deg'])):.1f}° {letters[end][float(row[f'{end}_deg']) < 0]}"
        for end in (first, last)
    ]
    return ends[0] if ends[0] == ends[1] else " to ".join(ends)


def fewest() -> str:
    """The table of the answer."""
    rows, walkers = rows_of("fewest"), rows_of("walker")
    names = list(dict.fromkeys(row["region"] for row in rows))
    header = ("Region", *KINDS_IN_DOCUMENT, "Walker 1200 km", "Walker 1000 km", "Walker 550 km")
    lines: list[tuple[str, ...]] = []
    for elevation in ("20.0", "25.0", "40.0", "60.0"):
        lines.append((f"**Elevation {float(elevation):g}°**", *[""] * (len(header) - 1)))
        for name in names:
            of_region = {
                row["orbit"]: _number(row)
                for row in rows
                if _is(row, region=name, min_elevation_deg=elevation)
            }
            of_walkers = {
                row["orbit_height_km"]: _walker(row)
                for row in walkers
                if _is(row, region=name, min_elevation_deg=elevation)
            }
            numbers = [of_region[orbit] for orbit in KINDS_IN_DOCUMENT.values()]
            lines.append((name, *numbers, *(of_walkers[height] for height in ("1200.0", "1000.0", "550.0"))))
    return markdown(header, lines)


def _is(row: Row, **wanted: str) -> bool:
    return all(row[name] == value for name, value in wanted.items())


def _number(row: Row) -> str:
    """A number, or how far the search went. With a star if smaller layouts are open, and with a dagger if it
    is that of an irregular arrangement: a double one where it is 2 and one satellite is proven not to be
    enough."""
    same = {name: row[name] for name in ("region", "min_elevation_deg", "orbit")}
    fewer = [int(other["num_sats"]) for other in rows_of("irregular") if _is(other, serves="True", **same)]
    if fewer:
        one_is_open = "1/1/0" in row["undecided"]
        return f"{min(fewer)}{'‡' if min(fewer) == 2 and not one_is_open else '†'}"
    if row["num_sats"]:
        is_geostationary = row["orbit"].startswith("24 h") and float(row["inclination_deg"]) == 0
        return row["num_sats"] + ("ᴳ" if is_geostationary else "") + ("*" if row["undecided"] else "")
    return "–" if row["orbit"] == "geostationary" else f">{int(row['at_least']) - 1}"


def _walker(row: Row) -> str:
    if row["num_sats"] == row["at_least"]:
        return row["num_sats"]
    return f"{row['at_least']} to {row['num_sats']}" if row["num_sats"] else f"{row['at_least']} or more"


def costs() -> str:
    """What some of the designs cost."""
    lines = []
    for table, region, elevation, orbit, name in COSTS:
        (row,) = [
            row for row in rows_of(table) if _is(row, region=region, min_elevation_deg=elevation, orbit=orbit)
        ]
        perigee, apogee = (f"{int(row[height]):,}" for height in ("perigee_km", "apogee_km"))
        lines.append(
            (
                f"{region.split(' countries')[0]}, {float(elevation):g}°",
                name,
                row["num_sats"],
                apogee if perigee == apogee else f"{perigee} to {apogee}",
                f"{row['always_above_deg']}°",
                f"{int(row['farthest_km']):,}",
                f"{float(row['delay_ms']):.0f}",
                row["extra_loss_dB"],
                f"{float(row['fastest_deg_per_min']):.2f}",
                f"{float(row['serving_pct']):.0f} %",
                f"{float(row['in_view_pct']):.0f} %",
                *_first_gaps(table, row),
            )
        )
    header = (
        *("Region, elevation", "Orbit", "Satellites", "Heights (km)", "Always above"),
        *("Distance up to (km)", "There and back (ms)", "More loss than from 1000 km (dB)"),
        *("Across the sky up to (°/min)", "In use", "In view", "Left alone: first gap"),
        "the same with SGP4",
    )
    return markdown(header, lines)


def in_use() -> str:
    """Satellites at work at one time, of the Walker constellations at 1000 km and of the 24-hour ellipses."""
    ellipses = {
        row["region"]: row
        for row in rows_of("fewest")
        if _is(row, min_elevation_deg="20.0", orbit="24 h, still apogee")
    }
    lines = []
    for walker in rows_of("in_use"):
        ellipse = ellipses[walker["region"]]
        at_once = int(ellipse["num_sats"]) * float(ellipse["serving_pct"]) / 100
        lines.append(
            (
                walker["region"],
                walker["num_sats"],
                f"{float(walker['serving_pct']):.0f} %",
                walker["serving_at_once"],
                ellipse["num_sats"],
                f"{float(ellipse['serving_pct']):.0f} %",
                f"{at_once:.1f}",
            )
        )
    header = (
        "Region",
        "Walker 1000 km",
        "In use",
        "At work at once",
        "24 h ellipse",
        "In use",
        "At work at once",
    )
    return markdown(header, lines)


def widths() -> str:
    """What the width of a region costs."""
    rows = rows_of("widths")
    boxes = dict.fromkeys((row["region"], row["west_deg"], row["east_deg"]) for row in rows)
    orbits = {
        name: orbit for name, orbit in KINDS_IN_DOCUMENT.items() if orbit in {row["orbit"] for row in rows}
    }
    lines = []
    for region, west, east in boxes:
        cells = [
            " / ".join(
                _number(row)
                for elevation in ("20.0", "40.0")
                for row in rows
                if _is(
                    row, region=region, west_deg=west, east_deg=east, orbit=orbit, min_elevation_deg=elevation
                )
            )
            for orbit in orbits.values()
        ]
        lines.append((region, f"{float(east) - float(west):g}°", *cells))
    return markdown(("Latitudes", "Width", *orbits), lines)


def _first_gaps(table: str, design: Row) -> tuple[str, str]:
    """Return the first gap by integration and by SGP4, of a row of `fewest.csv` or `gentlest.csv`."""
    same = {name: design[name] for name in ("region", "min_elevation_deg", "orbit")}
    (row,) = [row for row in rows_of("left_alone") if _is(row, table=table, **same)]

    def in_words(prefix: str) -> str:
        if row[f"{prefix}lost_day"] and row[f"{prefix}lost_day"] == row[f"{prefix}first_gap_day"]:
            return f"day {row[f'{prefix}lost_day']}, a satellite is lost"
        if row[f"{prefix}lost_day"]:
            return f"day {row[f'{prefix}first_gap_day']}; lost on day {row[f'{prefix}lost_day']}"
        return f"day {row[f'{prefix}first_gap_day']}" if row[f"{prefix}first_gap_day"] else "none in a year"

    return in_words(""), in_words("sgp4_") if row["sgp4_has_the_resonance"] == "True" else "not tested"


def left_alone() -> str:
    """Every kind of orbit in `fewest.csv`: what becomes of the designs in a year."""
    flown = [row for row in rows_of("left_alone") if row["table"] == "fewest"]
    lines = [
        _left_alone(name, [row for row in flown if row["orbit"] == orbit]) for orbit, name in NAMES.items()
    ]
    lines = [line for line in lines if line[1]]
    total = ["**Together**", *(sum(line[column] for line in lines) for column in range(1, 5)), "", "", "", ""]
    total[6] = sum(line[6] for line in lines)
    return markdown(
        (
            *("Orbit", "Cases", "With 0.3° to spare", "Of these, serve after a month", "No gap in a year"),
            *("First gap after (days)", "Of all cases, a satellite lost in a year"),
            *("SGP4: no gap in a year", "SGP4: lost"),
        ),
        [*lines, total],
    )


def _left_alone(name: str, rows: list[Row]) -> list[str | int]:
    spare = [row for row in rows if _to_spare_deg(row) >= LEAST_TO_SPARE_deg]
    gaps = sorted(int(row["first_gap_day"]) for row in spare if row["first_gap_day"])
    after_month = [row for row in spare if float(row["month_deg"]) >= float(row["min_elevation_deg"])]
    with_resonance = [row for row in rows if row["sgp4_has_the_resonance"] == "True"]
    spare_by_sgp4 = [row for row in spare if row["sgp4_has_the_resonance"] == "True"]
    if with_resonance:
        no_gap = sum(not row["sgp4_first_gap_day"] for row in spare_by_sgp4)
        by_sgp4 = [
            f"{no_gap} of {len(spare_by_sgp4)}",
            sum(bool(row["sgp4_lost_day"]) for row in with_resonance),
        ]
    else:
        by_sgp4 = ["not tested", "not tested"]
    return [
        name,
        len(rows),
        len(spare),
        len(after_month),
        len(spare) - len(gaps),
        f"{gaps[0]} to {gaps[-1]}" if len(gaps) > 1 else str(*gaps) or "–",
        sum(bool(row["lost_day"]) for row in rows),
        *by_sgp4,
    ]


def _to_spare_deg(row: Row) -> float:
    return float(row["always_above_deg"]) - float(row["min_elevation_deg"])


def searched() -> str:
    """Every kind of orbit in `fewest.csv`: how many designs there are, and how many smaller patterns stayed
    open."""
    lines = []
    for orbit, name in NAMES.items():
        rows = [row for row in rows_of("fewest") if row["orbit"] == orbit and row["num_sats"]]
        different = {
            (row["region"], row["nodes_deg"], row["eccentricity"], row["inclination_deg"]) for row in rows
        }
        if rows:
            lines.append((name, len(rows), len(different), sum(bool(row["undecided"]) for row in rows)))
    total = ("**Together**", *(sum(line[column] for line in lines) for column in (1, 2, 3)))
    return markdown(
        ("Orbit", "Cases with a design", "Different designs", "A smaller pattern is open"), [*lines, total]
    )


def irregular() -> str:
    """How often fewer satellites in irregular places served."""
    lines = []
    for orbit, name in NAMES.items():
        rows = [row for row in rows_of("irregular") if row["orbit"] == orbit]
        if rows:
            asked = {(row["region"], row["min_elevation_deg"]) for row in rows}
            served = {(row["region"], row["min_elevation_deg"]) for row in rows if row["serves"] == "True"}
            lines.append((name, len(asked), len(served)))
    total = ("**Together**", sum(line[1] for line in lines), sum(line[2] for line in lines))
    return markdown(("Orbit", "Numbers tried", "Beaten"), [*lines, total])


def known() -> str:
    """Three real systems beside what the search finds."""
    rows = rows_of("known")
    lines = []
    for flown, found in zip(rows[::2], rows[1::2], strict=True):
        lines.append(
            (
                flown["system"],
                flown["region"],
                f"{flown['num_sats']} satellites, {_orbit(flown)}",
                f"{flown['always_above_deg']}°",
                f"**{found['num_sats']}** for {float(found['min_elevation_deg']):g}°",
                _orbit(found),
                f"{found['always_above_deg']}°",
            )
        )
    header = (
        *("System", "Region here", "As it flies", "Always above"),
        *("The search needs", "Its highest design", "Always above"),
    )
    return markdown(header, lines)


def _orbit(row: Row) -> str:
    inclination_deg = round(float(row["inclination_deg"]), 2)
    return f"{int(row['perigee_km']):,} to {int(row['apogee_km']):,} km, {inclination_deg:g}°"


DOCUMENT_TABLES: tuple[Callable[[], str], ...] = (
    *(regions, fewest, costs, in_use, widths, left_alone, searched, irregular, known),
)

if __name__ == "__main__":
    print("\n\n".join(f"{table.__name__}\n\n{table()}" for table in DOCUMENT_TABLES))

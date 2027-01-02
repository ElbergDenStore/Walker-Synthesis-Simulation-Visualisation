"""The tables of docs/regional.md, made from the stored tables of the four studies that it sums up.

After one of them was made again, this prints what the page has to say:

    uv run python -m tests.docs.regional_page_tables
"""

from tests.synthesis.regional_ellipses.document_tables import fewest, markdown
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_overview import DATA, REGION, MIN_ELEVATION_deg, low_orbit_cost

Row = dict[str, str]
THREE_REGIONS = (REGION, "Denmark", "One place at 55° north")


def rows_of(table: str, /, **wanted: object) -> list[Row]:
    """Return the rows of `data/<table>.csv` that have these values, which may be numbers or text."""
    return [
        row
        for row in read_rows(DATA / f"{table}.csv")
        if all(_value(row[name]) == value for name, value in wanted.items())
    ]


def row_of(table: str, /, **wanted: object) -> Row:
    """Return the only such row."""
    (row,) = rows_of(table, **wanted)
    return row


def _value(text: str) -> object:
    try:
        return float(text)
    except ValueError:
        return text


HIGH_DESIGNS = (
    ("fewest", "6 h, circle", "Circle of 6 hours", "track", "–"),
    ("fewest", "12 h, circle", "Circle of 12 hours", "track", "GPS, for navigation"),
    (
        "fewest",
        "24 h, circle",
        "Circle of 24 hours, inclined",
        "track",
        "Michibiki (slightly stretched), NavIC",
    ),
    ("fewest", "12 h, still apogee", "Ellipse of 12 hours", "track, perigee", "Meridian, Arktika-M"),
    ("fewest", "16 h, still apogee", "Ellipse of 16 hours", "track, perigee", "ASBM, rounder"),
    ("fewest", "24 h, still apogee", "Ellipse of 24 hours, highest", "track, perigee", "none found today"),
    (
        "gentlest",
        "24 h, still apogee",
        "Ellipse of 24 hours, roundest",
        "track",
        "none found today (Sirius until 2016)",
    ),
    (
        "fewest",
        "12 h, held apogee",
        "Ellipse of 12 hours, apogee held",
        "track, perigee, apogee",
        "–",
    ),
    (
        "fewest",
        "24 h, held apogee",
        "Ellipse of 24 hours, apogee held",
        "track, perigee, apogee",
        "–",
    ),
)
"""Table, orbit, name on the page, what engines have to hold, and a real system of this kind."""


def one_region() -> str:
    """Every kind of design for the region of the figure, and what it costs."""
    header = (
        *("Kind of design", "Satellites", "Farthest (km)", "There and back (ms)", "More loss (dB)"),
        *("To be held", "Left alone: first gap", "How sure", "Flown by"),
    )
    lines: list[tuple[object, ...]] = []
    for height_km in (550, 1000, 1200):
        row = row_of("regional_ellipses/walker", **_here(), orbit_height_km=height_km)
        assert row["num_sats"] == row["at_least"]
        cost = low_orbit_cost(height_km)
        lines.append(
            (
                *(f"Walker for the band, {height_km} km", row["num_sats"], f"{cost.farthest_km:,.0f}"),
                *(f"{cost.delay_ms:.0f}", f"{cost.extra_loss_dB:.1f}", "height, places; no track"),
                *(
                    "not calculated",
                    "smallest",
                    "OneWeb's height, with many more" if height_km == 1200 else "–",
                ),
            )
        )
    own = rows_of("regional_designs/outlines", **_here())
    assert all(row["regional_sats"] == row["band_sats"] and row["walkers_save_at_most"] == "0" for row in own)
    blank = ("as the band",) * 3
    lines += [
        (
            *("Low, repeating track, for the region alone", "as many as the band", *blank),
            *(
                "track too",
                "not calculated",
                "no Walker Delta saves",
                "Yaogan-50: the track, not the service",
            ),
        ),
        ("Low, irregular", "not searched", *["–"] * 7),
        (
            *("Two low shells that slip past each other", f"cost {_two_shells():.2f} or more", *["–"] * 3),
            *("height, places", "not calculated", "dearer than one shell", "–"),
        ),
        ("Geostationary", "impossible", *["–"] * 7),
    ]
    lines += [_high_line(*design) for design in HIGH_DESIGNS]
    return markdown(header, lines)


def _here() -> dict[str, object]:
    return {"region": REGION, "min_elevation_deg": MIN_ELEVATION_deg}


def _two_shells() -> float:
    row = row_of("beyond_walker/splits", **_here())
    assert (row["first_height_km"], row["is_proven"]) == ("500.0", "True")
    return float(row["cost_at_least_if_both_slip"])


def _high_line(table: str, orbit: str, name: str, held: str, real: str) -> tuple[object, ...]:
    row = row_of(f"regional_ellipses/{table}", **_here(), orbit=orbit)
    if table == "fewest":
        assert row["num_sats"] == row["at_least"] and not row["undecided"]
    return (
        *(name, row["num_sats"], f"{int(row['farthest_km']):,}", f"{float(row['delay_ms']):.0f}"),
        *(row["extra_loss_dB"], held, first_gap(table, orbit)),
        *("smallest" if table == "fewest" else "serves; roundest found", real),
    )


def first_gap(table: str, orbit: str, region: str = REGION) -> str:
    """When a design that nobody corrects was first seen to fail, by the integration."""
    row = row_of(
        "regional_ellipses/left_alone",
        table=table,
        orbit=orbit,
        region=region,
        min_elevation_deg=MIN_ELEVATION_deg,
    )
    day = f"day {row['first_gap_day']}" if row["first_gap_day"] else "none seen in a year"
    return day + (f"; one is lost on day {row['lost_day']}" if row["lost_day"] else "")


COUNTED = {
    "Walker for the band, 550 km": "Walker 550 km",
    "Walker for the band, 1000 km": "Walker 1000 km",
    "Walker for the band, 1200 km": "Walker 1200 km",
    "Geostationary": "GEO",
    "Circle of 6 hours": "6 h circle",
    "Circle of 12 hours": "12 h circle",
    "Circle of 24 hours": "24 h circle",
    "Ellipse of 12 hours": "12 h ellipse",
    "Ellipse of 16 hours": "16 h ellipse",
    "Ellipse of 24 hours": "24 h ellipse",
}
"""The rows of the table of three regions, and the columns of the table in docs/regional_ellipses.md."""


def three_regions() -> str:
    """The numbers of satellites for three regions: the table of docs/regional_ellipses.md, turned round."""
    lines = [
        [cell.strip().strip("*") for cell in line.strip("|").split("|")] for line in fewest().splitlines()
    ]
    header = lines[0]
    numbers: dict[tuple[str, str], dict[str, str]] = {}
    elevation = ""
    for line in lines[2:]:
        if line[0].startswith("Elevation"):
            elevation = line[0].removeprefix("Elevation ")
        else:
            numbers[line[0], elevation] = dict(zip(header, line, strict=True))
    columns = [(region, elevation) for region in THREE_REGIONS for elevation in ("20°", "40°")]
    return markdown(
        (
            "Kind of design",
            *(f"{region.split(' countries')[0]}, {elevation}" for region, elevation in columns),
        ),
        ((name, *(numbers[column][source] for column in columns)) for name, source in COUNTED.items()),
    )


LOW_SAVINGS = (
    ("regional_designs/savings", "outlines", "Denmark", 25, "15/1"),
    ("regional_designs/savings", "outlines", "Denmark", 25, "13/1"),
    ("beyond_walker/savings", "", "Denmark", 20, "15/1"),
    ("regional_designs/savings", "cases", "One place at 55° north", 25, "15/1"),
    ("beyond_walker/savings", "", "One place at 55° north", 20, "13/1"),
    ("beyond_walker/savings", "", "One place at 35° north", 20, "15/1"),
    ("beyond_walker/savings", "", "One place at 35° north", 20, "12/1"),
    ("regional_designs/savings", "outlines", "New Zealand", 25, "15/1"),
    ("regional_designs/savings", "outlines", "New Zealand's main islands", 25, "13/1"),
    ("regional_designs/savings", "outlines", "Greenland", 20, "15/1"),
)


def low_savings() -> str:
    """Low designs that save satellites on perfect circles, and what is left of the saving."""
    lines = []
    for table, question, region, elevation, track in LOW_SAVINGS:
        wanted = {"region": region, "min_elevation_deg": elevation, "track": track}
        row = row_of(table, **wanted, **({"table": question} if question else {}))
        is_irregular = not question
        sats = row["sats"] if is_irregular else row["regional_sats"]
        planes = row["planes"] if is_irregular else row["regional_planes"]
        spare = min(float(value) for name, value in row.items() if "spare_deg_day" in name)
        taken_by = {"outlines": ", outline", "cases": "", "": ", box" if region == "Denmark" else ""}[
            question
        ]
        lines.append(
            (
                *(f"{region}{taken_by}", f"{elevation}°", f"{float(row['orbit_height_km']):.0f} km"),
                *(row["band_sats"], row["band_sats_5_km_higher"], f"**{sats}** in {planes}"),
                "irregular" if is_irregular else "regular",
                "no gap found" if spare >= 0 else "has gaps",
            )
        )
    header = ("Region", "Elevation", "Height", "Band, same height", "Band, 5 km higher")
    return markdown((*header, "For the region: satellites in planes", "Pattern", "Flown with SGP4"), lines)


def real_systems() -> str:
    """What real systems do."""
    lines = [
        (
            "ASBM (Norway)",
            _served("ASBM"),
            "ellipses of 16 hours",
            _cap("ASBM"),
            "too new to say how well the track is held",
        ),
        (
            "Arktika-M (Russia)",
            _served("Arktika-M"),
            "ellipses of 12 hours",
            _cap("Arktika-M"),
            _held("ARKTIKA-M"),
        ),
        (
            "Meridian (Russia)",
            _served("Meridian"),
            "ellipses of 12 hours",
            _cap("Meridian"),
            _held("MERIDIAN"),
        ),
        (
            "Michibiki (Japan)",
            _served("Michibiki"),
            "24 hours, some inclined",
            _share("Michibiki"),
            _held("QZS"),
        ),
        (
            *("NavIC (India)", _served("NavIC, four at once"), "24 hours, some inclined"),
            *(_share("NavIC, four at once"), _held("IRNSS")),
        ),
        (
            *("BeiDou, its 24-hour part (China)", _served("BeiDou, 24 hours only, four at once")),
            *("24 hours, some inclined", _share("BeiDou, 24 hours only, four at once"), _held("BEIDOU")),
        ),
        (
            *("Yaogan-50 (China)", *_common_track("YAOGAN"), "never one always in view"),
            "one track today; not known if it is held, or why it was chosen",
        ),
        (
            *("Korsat-1, 2 and 4 (South Korea)", *_common_track("KORSAT"), "never one always in view"),
            "reported to be made for Korea by its inclination (one news page, read through a search engine)",
        ),
        _oneweb(),
    ]
    return markdown(
        ("System", "Satellites", "Orbit", "Keeps a satellite above 20°", "Held, or in step"), lines
    )


def _service(system: str) -> Row:
    return row_of("real_regional/service", system=system, min_elevation_deg=20)


def _served(system: str) -> str:
    return _service(system)["num_sats"]


def _cap(system: str) -> str:
    return f"all around from {float(_service(system)['all_around_south_deg']):g}° N"


def _share(system: str) -> str:
    row = _service(system)
    four = ", four at once" if row["num_needed"] == "4" else ""
    return f"over {float(row['served_pct_of_earth']):.0f} % of the Earth{four}"


def _held(name: str) -> str:
    rows = [
        row for row in rows_of("real_regional/held_systems", name=name, state="working") if row["days"] == "1"
    ]
    (row,) = rows
    return f"track held within {float(row['band_deg_largest']):.1f}° in eleven months"


def _common_track(group: str) -> tuple[str, str]:
    rows = rows_of("real_regional/common_tracks", group=group)
    first = rows[0]
    day = "a day" if first["days"] == "1" else f"in {first['days']} days"
    height_km, inclination_deg = float(first["orbit_height_km"]), float(first["inclination_deg"])
    orbit = f"{height_km:.0f} km, {inclination_deg:.0f}°, {first['turns']} turns {day}"
    return f"{len(rows)} in {first['num_planes']} planes", orbit


def _oneweb() -> tuple[str, ...]:
    planes = rows_of("real_regional/planes_by_height", period="today")
    heights_km = [float(row["orbit_height_km"]) for row in planes]
    return (
        "OneWeb",
        f"{sum(int(row['num_sats']) for row in planes)} in {len(planes)} planes",
        f"{min(heights_km):.0f} to {max(heights_km):.0f} km",
        "a band, not a region; not calculated here",
        "the planes with each other, not the satellites",
    )


TABLES = (one_region, three_regions, low_savings, real_systems)

if __name__ == "__main__":
    print("\n\n".join(table() for table in TABLES))

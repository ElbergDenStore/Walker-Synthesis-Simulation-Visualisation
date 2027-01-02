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
    ("fewest", "6 h, circle", "Circle of 6 hours"),
    ("fewest", "12 h, circle", "Circle of 12 hours"),
    ("fewest", "24 h, circle", "Circle of 24 hours, inclined"),
    ("fewest", "12 h, still apogee", "Ellipse of 12 hours"),
    ("fewest", "16 h, still apogee", "Ellipse of 16 hours"),
    ("fewest", "24 h, still apogee", "Ellipse of 24 hours, highest"),
    ("gentlest", "24 h, still apogee", "Ellipse of 24 hours, roundest"),
    ("fewest", "8 h, held apogee", "Ellipse of 8 hours, apogee held"),
    ("fewest", "12 h, held apogee", "Ellipse of 12 hours, apogee held"),
    ("fewest", "24 h, held apogee", "Ellipse of 24 hours, apogee held"),
)
"""Table, orbit, and name on the page."""


def one_region() -> str:
    """What each kind of design costs for the region of the figure."""
    lines: list[tuple[object, ...]] = []
    for height_km in (550, 1000, 1200):
        row = row_of("regional_ellipses/walker", **HERE, orbit_height_km=height_km)
        assert row["num_sats"] == row["at_least"]
        cost = low_orbit_cost(height_km)
        lines.append(
            (
                *(f"Walker for the band, {height_km} km", row["num_sats"], f"{cost.farthest_km:,.0f}"),
                *(f"{cost.delay_ms:.0f}", f"{cost.extra_loss_dB:.1f}", "not calculated"),
            )
        )
    lines += [_high_line(*design) for design in HIGH_DESIGNS]
    header = ("Kind of design", "Satellites", "Farthest (km)", "Up and down (ms)", "More loss (dB)")
    return markdown((*header, "First gap if left alone"), lines)


HERE: dict[str, object] = {"region": REGION, "min_elevation_deg": MIN_ELEVATION_deg}


def _high_line(table: str, orbit: str, name: str) -> tuple[object, ...]:
    row = row_of(f"regional_ellipses/{table}", **HERE, orbit=orbit)
    if table == "fewest":  # the page calls these proven to be the smallest
        assert row["num_sats"] == row["at_least"] and not row["undecided"]
    return (
        *(name, row["num_sats"], f"{int(row['farthest_km']):,}", f"{float(row['delay_ms']):.0f}"),
        *(row["extra_loss_dB"], first_gap(table, orbit)),
    )


def first_gap(table: str, orbit: str, region: str = REGION) -> str:
    """When a design that nobody corrects was first seen to fail: by the integration, and by SGP4 where that
    has the resonance that matters."""
    row = row_of(
        "regional_ellipses/left_alone",
        table=table,
        orbit=orbit,
        region=region,
        min_elevation_deg=MIN_ELEVATION_deg,
    )
    days = [row["first_gap_day"]]
    if row["sgp4_has_the_resonance"] == "True":
        days.append(row["sgp4_first_gap_day"])
    in_words = [f"day {day}" if day else "none seen in a year" for day in days]
    comes_down = "; one comes down" if row["lost_day"] else ""
    return " or ".join(dict.fromkeys(in_words)) + comes_down


COUNTED = {
    "Walker for the band, 1000 km": "Walker 1000 km",
    "Geostationary": "GEO",
    "Circle of 24 hours": "24 h circle",
    "Ellipse of 12 hours": "12 h ellipse",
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


def usable_savings() -> list[dict[str, str]]:
    """Of each place and country the low design with the largest share of satellites saved against the band
    5 km higher, among those without a gap with SGP4. Countries are taken by their outline."""
    targets = (
        ("New Zealand", "outlines"),
        ("New Zealand's main islands", "outlines"),
        ("Denmark", "outlines"),
        ("One place at 55° north", "cases"),
        ("One place at 35° north", "cases"),
    )
    regular = [{**row, "pattern": "regular"} for row in rows_of("regional_designs/savings")]
    irregular = [
        {**row, "pattern": "irregular", "table": "cases", "regional_sats": row["sats"]}
        | {"regional_planes": row["planes"]}
        for row in rows_of("beyond_walker/savings")
    ]
    best = []
    for region, table in targets:
        usable = [
            row
            for row in regular + irregular
            if (row["region"], row["table"]) == (region, table)
            and all(float(value) >= 0 for name, value in row.items() if "spare_deg_day" in name)
        ]
        best.append(
            min(usable, key=lambda row: int(row["regional_sats"]) / int(row["band_sats_5_km_higher"]))
        )
    return best


def could_fewer_do(row: dict[str, str]) -> str:
    """What is proven about smaller designs on the same track."""
    wanted = {name: _value(row[name]) for name in ("region", "min_elevation_deg", "track")}
    if row["pattern"] == "irregular":
        bound = row_of("beyond_walker/irregular", **wanted)["lower_bound"]
        return f"open; fewer than {bound} cannot"
    searched = row_of(f"regional_designs/{row['table']}", **wanted)
    fewest = int(searched["band_sats"]) - int(searched["walkers_save_at_most"])
    assert searched["num_undecided_layouts"] == "0"
    return "no Walker Delta" if fewest == int(row["regional_sats"]) else f"open for {fewest}"


def low_savings() -> str:
    """Low designs that save satellites and show no gap with SGP4."""
    lines = []
    for row in usable_savings():
        assert row["regional_planes"] == row["regional_sats"]  # the page says so
        kind = "" if row["pattern"] == "regular" else " (irregular)"
        elevation, height_km = float(row["min_elevation_deg"]), float(row["orbit_height_km"])
        lines.append(
            (
                *(row["region"], f"{elevation:g}°, {height_km:.0f} km", f"**{row['regional_sats']}**{kind}"),
                *(row["band_sats"], row["band_sats_5_km_higher"], f"{row['km_higher']} km higher"),
                could_fewer_do(row),
            )
        )
    header = ("Region", "Elevation, height", "For the region", "Band, same height", "Band, 5 km higher")
    return markdown((*header, "Band needs as few from", "Could fewer do on this track?"), lines)


def real_systems() -> str:
    """What five real systems do."""
    planes = rows_of("real_regional/planes_by_height", period="today")
    heights_km = [float(row["orbit_height_km"]) for row in planes]
    yaogan = rows_of("real_regional/common_tracks", group="YAOGAN")
    height_km, inclination_deg = (float(yaogan[0][name]) for name in ("orbit_height_km", "inclination_deg"))
    share_pct = float(_service("Michibiki")["served_pct_of_earth"])
    lines = [
        ("ASBM (Norway)", _served("ASBM"), "ellipses of 16 hours", _cap("ASBM")),
        ("Meridian (Russia)", _served("Meridian"), "ellipses of 12 hours", _cap("Meridian")),
        (
            *("Michibiki (Japan)", _served("Michibiki"), "24 hours, some inclined, some over the equator"),
            f"{share_pct:.0f} % of the Earth, around Japan's longitudes",
        ),
        (
            *("Yaogan-50 (China)", f"{len(yaogan)}, each in its own plane"),
            f"{height_km:.0f} km, {inclination_deg:.0f}°, one track of {yaogan[0]['turns']} turns a day",
            "nowhere",
        ),
        (
            *("OneWeb", f"{sum(int(row['num_sats']) for row in planes)} in {len(planes)} planes"),
            f"{min(heights_km):.0f} to {max(heights_km):.0f} km, planes held in step",
            "not calculated; built for a band",
        ),
    ]
    return markdown(
        ("System", "Satellites today", "Orbit", "Where one always stands at 20° or higher"), lines
    )


def _service(system: str) -> Row:
    return row_of("real_regional/service", system=system, min_elevation_deg=20)


def _served(system: str) -> str:
    return _service(system)["num_sats"]


def _cap(system: str) -> str:
    return f"everywhere from {float(_service(system)['all_around_south_deg']):g}° N"


TABLES = (one_region, three_regions, low_savings, real_systems)

if __name__ == "__main__":
    print("\n\n".join(table() for table in TABLES))

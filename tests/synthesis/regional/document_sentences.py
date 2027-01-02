"""The sentences of docs/regional_designs.md that hold numbers, made from the stored tables.

`test_document.py` looks for them in the document. When a stored table changes, what these functions return is
the new text."""

from tests.synthesis.regional.document_tables import (
    at_km,
    best_saving,
    in_degrees,
    in_words,
    rows_by_track,
    share,
    without_far_end,
)
from tests.synthesis.regional.stored_rows import EDGES, KINDS, ROWS, SAVINGS, SMALLEST, holds_with_sgp4, saved
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.synthesis.regional.outlines import MAIN_ISLANDS, OUTLINES
from walkersim.synthesis.regional.tables import is_saving

Row = dict[str, str]
NUMBERS = "none one two three four five six seven eight nine ten eleven twelve".split()
NEW_ZEALAND = ("New Zealand", MAIN_ISLANDS)


def savings_of(*regions: str, table: str = "outlines") -> list[Row]:
    """The designs of some regions that save satellites."""
    return [row for key, row in SAVINGS.items() if key[0] == table and key[1] in regions]


def is_left(row: Row) -> bool:
    """Whether a design leaves no gap with SGP4, and saves satellites against the band 5 km higher too."""
    return holds_with_sgp4(row) and saved(row, 5) > 0


def what_is_left() -> str:
    """The first lines of the answer."""
    num_cases = sum(table == "outlines" for table, _ in ROWS)
    rows = savings_of(*OUTLINES)
    left = list(filter(is_left, rows))
    of_new_zealand = [row for row in left if row["region"] in NEW_ZEALAND]
    (denmark,) = [row for row in left if row["region"] not in NEW_ZEALAND]
    assert denmark["region"] == "Denmark"
    return (
        f"{NUMBERS[len(OUTLINES)].capitalize()} regions were searched by the outline of their land, in "
        f"{num_cases} cases. {len(rows)} of these save satellites at equal height. {len(left)} are left if "
        "the design must also show no gap when flown with SGP4, and must still save against the band 5 km "
        f"higher: {NUMBERS[len(of_new_zealand)]} for New Zealand, and "
        f"{NUMBERS[len(left) - len(of_new_zealand)]} for Denmark ({denmark['regional_sats']} satellites for "
        f"{denmark['band_sats']})."
    )


def to_quote() -> str:
    """The sentence that the numbers carry."""
    num_cases = sum(table == "outlines" for table, _ in ROWS)
    left = list(filter(is_left, savings_of(*OUTLINES)))
    whole, islands = (best_saving("outlines", name) for name in NEW_ZEALAND)
    (denmark,) = [row for row in left if row["region"] == "Denmark"]
    assert is_left(whole) and is_left(islands)
    return (
        "For a region that spans the distance between neighbouring ground tracks (24 to 30 degrees of "
        "longitude) at all of its latitudes, no constellation of one low circular shell needs fewer "
        "satellites "
        "than for the whole band, also if the ground track repeats. In a search of Walker Deltas on six "
        f"repeating tracks for {NUMBERS[len(OUTLINES)]} regions by the outline of their land, {len(left)} of "
        f"{num_cases} cases gave a design that needs fewer than the band 5 km higher and showed no gap when "
        f"flown with SGP4. For New Zealand it saved up to {share(whole, 5)}, and up to {share(islands, 5)} "
        f"without its islands in the far south; for Denmark {share(denmark, 5)}; and nothing for Greenland, "
        "the Nordic countries, Uganda and Indonesia."
    )


def kinds() -> str:
    """How many designs have their gaps where."""
    of_outlines = [row for key, row in KINDS.items() if key[0] == "outlines"]
    at_an_end, in_the_middle, at_most = (
        [row for row in of_outlines if row["gaps"] == kind]
        for kind in ("at an end", "in the middle", "at most latitudes")
    )
    as_the_band = sum(row["band_sats_of_covered"] == row["regional_sats"] for row in at_an_end)
    return (
        f"Of the {len(of_outlines)} designs for an outline, {NUMBERS[len(at_an_end)]} have gaps only at an "
        f"end of the region's latitudes, {NUMBERS[len(in_the_middle)]} also in the middle, and "
        f"{NUMBERS[len(at_most)]} at most latitudes. {NUMBERS[as_the_band].capitalize()} of the first kind "
        "have exactly as many satellites as a band for the other latitudes needs."
    )


def main_islands() -> str:
    """The best design for the main islands, and what it is."""
    row = best_saving("outlines", MAIN_ISLANDS)
    kind = KINDS["outlines", MAIN_ISLANDS, row["min_elevation_deg"], row["track"]]
    return (
        f"the best is {row['regional_sats']} satellites for {row['band_sats']} ({in_degrees(row)}, "
        f"{at_km(row)} km). It is a constellation for the band from {in_words(kind['covered_from_deg'])} to "
        f"{in_words(kind['covered_to_deg'])}, which needs {kind['band_sats_of_covered']} too, placed so that "
        "it takes the south with it"
    )


def new_zealand() -> str:
    """The best design for the whole country, and the band for the main islands."""
    row = best_saving("outlines", "New Zealand")
    (without,) = [band for of_row, band in without_far_end("New Zealand") if of_row is row]
    return (
        f"{row['regional_sats']} satellites for {row['band_sats']} ({in_degrees(row)}, {at_km(row)} km). But "
        f"an ordinary band for the main islands alone needs {without} there"
    )


def greenland() -> str:
    """Greenland's only saving."""
    (row,) = savings_of("Greenland")
    return (
        f"Greenland's only design with a saving has {row['regional_sats']} satellites for "
        f"{row['band_sats']}, at {at_km(row)} km. 1 km higher the band needs {row['band_sats_1_km_higher']}"
    )


def one_place() -> str:
    """The best design for a single place, and how many of them are left."""
    row = best_saving("cases", "One place at 55° north")
    places = [row for key, row in SAVINGS.items() if "north" in key[1]]
    return (
        f"At 55° north {row['regional_sats']} satellites do for {row['band_sats']} ({in_degrees(row)}, "
        f"{at_km(row)} km), {share(row, 0).split('(')[1].rstrip(')')}. {sum(map(is_left, places))} of the "
        f"{len(places)} designs for a single place with a saving are left by the same two tests"
    )


def nordic_cases() -> str:
    """In how many cases the two Nordic regions, as boxes and by outline, save nothing."""
    names = ("Nordic countries to the Pole", "The paper's region")
    rows = [row for table, row in ROWS if table in ("cases", "outlines") and row["region"] in names]
    return f"{NUMBERS[sum(map(is_saving, rows))]} of {len(rows)} cases"


def hemispheres() -> str:
    """How many of New Zealand's designs hold only in the south."""
    rows = savings_of(*NEW_ZEALAND)
    lost = [row for row in rows if float(row["sgp4_spare_deg_mirrored"]) < 0]
    of_main = sum(row["region"] == MAIN_ISLANDS for row in lost)
    assert all(map(holds_with_sgp4, rows))
    return (
        f"All {len(rows)} designs for New Zealand hold. For a mirror image of the country in the north, "
        f"{NUMBERS[len(lost)]} of them have a gap: {NUMBERS[len(lost) - of_main]} of the "
        f"{NUMBERS[len(savings_of('New Zealand'))]} for the whole country and {NUMBERS[of_main]} of the "
        f"{NUMBERS[len(savings_of(MAIN_ISLANDS))]} for the main islands"
    )


def gone() -> str:
    """Which savings 5 km of height undo."""
    rows = [row for row in SAVINGS.values() if saved(row, 5) == 0]
    parts = [
        f"{row['regional_sats']} for {row['band_sats']} ({row['region']}, {row['track']})" for row in rows
    ]
    return (
        f"{NUMBERS[len(rows)].capitalize()} of all {len(SAVINGS)} savings are gone 5 km higher: "
        f"{', '.join(parts)}"
    )


def km_range(*regions: str) -> str:
    """How much higher the band needs no more than the designs for some outlines."""
    higher_km = [int(row["km_higher"]) for row in savings_of(*regions)]
    return f"{min(higher_km)} to {max(higher_km)} km"


def planes() -> str:
    """How many designs have one satellite in each plane."""
    alone = sum(row["regional_planes"] == row["regional_sats"] for row in SAVINGS.values())
    return f"{alone} of the {len(SAVINGS)} designs with a saving have as many planes as satellites"


def far_ends() -> str:
    """In how many cases the band without a far end is as small as the design."""
    pairs = [
        int(without) <= int(row["regional_sats"])
        for region in ("New Zealand", "Indonesia")
        for row, without in without_far_end(region)
    ]
    return f"In {NUMBERS[sum(pairs)]} of these {NUMBERS[len(pairs)]} cases"


def smallest_of_track() -> str:
    """What is known of the smallest design of each track."""
    proven = sum(row["status"] == "proven smallest" for row in SMALLEST)
    above = sum(float(row["inclination_deg"]) > 90 for row in SMALLEST)
    (islands,) = [
        row
        for row in SMALLEST
        if (row["table"], row["region"], row["min_elevation_deg"], row["track"])
        == ("outlines", MAIN_ISLANDS, "25.0", "13/1")
    ]
    return (
        f"For {proven} of the {len(SMALLEST)} rows it is proven to be the smallest Walker Delta. {above} lie "
        "above 90 degrees. There a saving can shrink: on 13/1 with 25° the main islands of New "
        f"Zealand need {islands['smallest_sats']} satellites at {at_km(islands)} km, and their band "
        f"{islands['band_sats']} at that height"
    )


def flown(which: str) -> str:
    """How many designs leave no gap with SGP4."""
    rows = [row for key, row in SAVINGS.items() if (key[0] == "outlines") == (which == "outlines")]
    return f"{sum(map(holds_with_sgp4, rows))} of the {len(rows)} designs for {which}"


def lost_in_the_north() -> str:
    """How many of New Zealand's designs have a gap in the other hemisphere, as a word."""
    return NUMBERS[sum(float(row["sgp4_spare_deg_mirrored"]) < 0 for row in savings_of(*NEW_ZEALAND))]


def south_of_greenland() -> str:
    """What the band needs from Greenland's tip, and from where the strips are wide."""
    of_row = [
        edge
        for edge in EDGES
        if (edge["region"], edge["min_elevation_deg"], edge["track"]) == ("Greenland", "20.0", "15/1")
    ]
    wide_from = rows_by_track("outlines", "Greenland", "20.0")["15/1"]["wide_from_deg"]
    (wide,) = [edge for edge in of_row if edge["south_deg"] == wide_from]
    return (
        f"{of_row[0]['band_sats']} satellites from {in_words(of_row[0]['south_deg'])} and "
        f"{wide['band_sats']} from {in_words(wide_from)}, on 15/1 with 20°"
    )


def few_planes() -> str:
    """The band of the place at 55 degrees from few planes."""
    place = best_saving("cases", "One place at 55° north")
    (few,) = [
        row
        for row in read_rows(TABLES / "fewer_planes.csv")
        if (row["region"], row["num_planes"]) == (place["region"], "4")
    ]
    return (
        f"the place at 55° from {few['num_sats']} satellites in {few['num_planes']} planes against "
        f"{place['regional_sats']} in {place['regional_planes']}"
    )


def places() -> str:
    """What the single places at every tenth degree save."""
    rows = [row for table, row in ROWS if table == "places"]
    saving = list(filter(is_saving, rows))
    best = max(saving, key=lambda row: float(row["saved_pct"]))
    assert not {"0° north", "80° north"} & {row["region"] for row in saving}
    return (
        f"Of the {len(rows)} cases in `places.csv`, a place at every tenth degree of latitude with 20° on "
        f"four tracks, {len(saving)} save satellites: none at 0° and 80°, and at most "
        f"{float(best['saved_pct']):.0f} %, at {best['region'].split('°')[0]}°."
    )

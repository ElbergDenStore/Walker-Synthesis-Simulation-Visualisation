"""The sentences of docs/regional_designs.md that hold many numbers, made from the stored tables.

`test_document.py` looks for them in the document. When a stored table changes, what these functions return is
the new text."""

from tests.synthesis.regional.document_tables import at_km, best_saving, in_degrees, share, without_far_end
from tests.synthesis.regional.stored_rows import (
    ROWS,
    SAVINGS,
    SMALLEST,
    holds_with_sgp4,
    saved,
    sgp4_spare_deg,
)
from walkersim.synthesis.regional.outlines import MAIN_ISLANDS
from walkersim.synthesis.regional.tables import is_saving

Row = dict[str, str]
NUMBERS = "none one two three four five six seven eight nine ten eleven twelve".split()


def savings_of(table: str, region: str) -> list[Row]:
    """The designs of a region that save satellites."""
    return [row for key, row in SAVINGS.items() if key[:2] == (table, region)]


def to_quote() -> str:
    """The sentence that the numbers carry."""
    greenland, islands = (best_saving("outlines", name) for name in ("Greenland", MAIN_ISLANDS))
    return (
        "For a region that spans the distance between neighbouring ground tracks (24 to 30 degrees of "
        "longitude) at all of its latitudes, no constellation of one circular shell needs fewer satellites "
        "than for the whole band, also if the ground track repeats. In a search of Walker Deltas on six "
        "repeating tracks, none was found that serves the land of the Nordic countries, with the sea "
        "between, with fewer. Against the band 5 km higher, the best design for Greenland saved "
        f"{share(greenland, 5)} and the best one for New Zealand's main islands, at most 5 degrees wide at "
        f"each latitude, {share(islands, 5)}."
    )


def nordic_cases() -> str:
    """In how many cases the two Nordic regions, as boxes and by outline, save nothing."""
    names = ("Nordic countries to the Pole", "The paper's region")
    rows = [row for table, row in ROWS if table in ("cases", "outlines") and row["region"] in names]
    return f"{NUMBERS[sum(map(is_saving, rows))]} of {len(rows)} cases"


def count_saving(table: str, region: str) -> str:
    """In how many of its twelve cases a region saves satellites, as a word."""
    return NUMBERS[len(savings_of(table, region))]


def km_range() -> str:
    """How much higher the band needs no more than the designs for outlines."""
    higher_km = [int(row["km_higher"]) for key, row in SAVINGS.items() if key[0] == "outlines"]
    return f"{min(higher_km)} to {max(higher_km)}"


def new_zealand() -> str:
    """Its two named designs, at their height and 5 km higher."""
    first, second = (SAVINGS["outlines", "New Zealand", "25.0", track] for track in ("15/1", "14/1"))
    return (
        f"{first['regional_sats']} satellites where the band needs {first['band_sats']} at {at_km(first)} "
        f"km, and {second['regional_sats']} where it needs {second['band_sats']} at {at_km(second)} km. 5 km "
        f"higher the band needs {first['band_sats_5_km_higher']} and {second['band_sats_5_km_higher']}."
    )


def far_islands() -> str:
    """What the far islands of New Zealand cost the band."""
    parts = [
        f"{without} and {row['regional_sats']} ({row['track']}, {in_degrees(row)})"
        for row, without in without_far_end("New Zealand")
    ]
    fewer = sum(int(without) < int(row["regional_sats"]) for row, without in without_far_end("New Zealand"))
    return (
        "The main islands end at 47.3° south. An ordinary band for them alone, and the design for the "
        f"outline of the whole country at the same height, need: {', '.join(parts)}. In {NUMBERS[fewer]} of "
        f"these {NUMBERS[len(parts)]} cases the band for the main islands is the smaller one."
    )


def south_of_indonesia() -> str:
    """The same for Indonesia."""
    parts = [
        f"{without} where the design has {row['regional_sats']}"
        for row, without in without_far_end("Indonesia")
    ]
    return f"a band from 10.4° south, without them, needs {', and '.join(parts)}."


def main_islands() -> str:
    """Every saving of the main islands by their outline."""
    return ", ".join(
        f"{row['regional_sats']} for {row['band_sats']} at {at_km(row)} km ({row['track']}, "
        f"{in_degrees(row)})"
        for row in savings_of("outlines", MAIN_ISLANDS)
    )


def gone() -> str:
    """Which savings a kilometre of height undoes."""
    rows = [row for row in SAVINGS.values() if saved(row, 1) == 0]
    parts = [
        f"{row['regional_sats']} for {row['band_sats']} ({row['region']}, {row['track']})" for row in rows
    ]
    return (
        f"Of the {len(SAVINGS)} designs that save satellites, {len(rows)} save none against the band 1 km "
        f"higher: {', '.join(parts)}."
    )


def planes() -> str:
    """How many designs have one satellite in each plane."""
    texts = []
    for name in ("boxes and places", "outlines"):
        rows = flown(name)
        alone = sum(row["regional_planes"] == row["regional_sats"] for row in rows)
        texts.append(f"{alone} of the {len(rows)} designs for {name}")
    return f"So it is for {' and for '.join(texts)}. Greenland's 105 fly on three tracks, in 35 planes."


def proven_smallest() -> str:
    """How many rows have a proven smallest design."""
    return f"{sum(row['status'] == 'proven smallest' for row in SMALLEST)} of the {len(SMALLEST)} rows"


def above_90_deg() -> str:
    """How many of them lie above 90 degrees."""
    return f"{sum(float(row['inclination_deg']) > 90 for row in SMALLEST)} of the {len(SMALLEST)}"


def band_needs_fewer() -> str:
    """In how many rows the band needs fewer at the height of the smallest design."""
    return f"In {sum(int(row['band_sats']) < int(row['smallest_sats']) for row in SMALLEST)} rows"


def flown(which: str) -> list[Row]:
    """The designs for outlines, or those for boxes and places."""
    return [row for key, row in SAVINGS.items() if (key[0] == "outlines") == (which == "outlines")]


def hold(which: str) -> str:
    """How many of them have no gap with SGP4."""
    return f"{sum(map(holds_with_sgp4, flown(which)))} of the {len(flown(which))} designs for {which}"


def fail(which: str) -> str:
    """Those that have a gap, and by how much."""
    parts = [
        f"{row['region']}, {row['track']}, {in_degrees(row)} ({row['regional_sats']} satellites, "
        f"{-sgp4_spare_deg(row):.2f}°)"
        for row in flown(which)
        if not holds_with_sgp4(row)
    ]
    return f"The others, with the elevation that they lack: {'; '.join(parts)}."


def mirrored() -> str:
    """New Zealand's designs in the south and in the north."""
    parts = [
        f"{row['regional_sats']} satellites {float(row['sgp4_spare_deg_day_0']):+.2f}° and "
        f"{float(row['sgp4_spare_deg_mirrored']):+.2f}°"
        for row in savings_of("outlines", "New Zealand")
    ]
    return (
        "How far the lowest elevation of the designs for its outline is above the limit, and that of the "
        f"same designs for a mirror image of the country in the north: {'; '.join(parts)}."
    )

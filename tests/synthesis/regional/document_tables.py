"""The tables of docs/regional_designs.md, made from the stored tables.

`test_document.py` looks for them in the document. When a stored table changes, what these functions return
is the new text."""

from tests.synthesis.regional.stored_rows import EDGES, ROWS, SAVINGS, SMALLEST, holds_with_sgp4, saved
from walkersim.synthesis.regional.cases import OnTrack
from walkersim.synthesis.regional.outlines import MAIN_ISLANDS, OUTLINES
from walkersim.synthesis.regional.tables import is_saving

Row = dict[str, str]
TRACKS = ("15/1", "14/1", "41/3", "27/2", "13/1", "12/1")
ELEVATIONS = {"20.0": "Minimum elevation 20°:", "25.0": "Minimum elevation 25°:"}
MARKS = {OnTrack.YES: "", OnTrack.STAR: " ˢ", OnTrack.GAP: " ᵍ", OnTrack.UNDECIDED: " ᵘ"}
OPENING = (
    ("outlines", "Greenland", "Greenland, outline"),
    ("outlines", "Nordic countries to the Pole", "Nordic countries to the Pole, outline"),
    ("outlines", "The paper's region", "The paper's region, outline"),
    ("outlines", "New Zealand", "New Zealand with its far islands, outline"),
    ("outlines", MAIN_ISLANDS, f"{MAIN_ISLANDS}, outline"),
    ("outlines", "Denmark", "Denmark, outline"),
    ("outlines", "Uganda", "Uganda, outline"),
    ("outlines", "Indonesia", "Indonesia, outline"),
    ("cases", "One place at 55° north", "One place at 55° north"),
)
LEFT_OUT = {
    "Greenland": "the tip, south of 60.3°",
    "New Zealand": "the Auckland and Campbell Islands",
    "Indonesia": "Rote and Savu",
}


def in_degrees(row: Row) -> str:
    """The minimum elevation of a row, for example "25°"."""
    return f"{float(row['min_elevation_deg']):.0f}°"


def at_km(row: Row) -> str:
    """The height of a row in whole kilometres."""
    return f"{float(row['orbit_height_km']):.0f}"


def rows_by_track(table: str, region: str, min_elevation: str) -> dict[str, Row]:
    """The stored rows of one region and elevation."""
    return {
        row["track"]: row
        for name, row in ROWS
        if (name, row["region"], row["min_elevation_deg"]) == (table, region, min_elevation)
    }


def grid(table: str, regions: tuple[str, ...], min_elevation: str) -> str:
    """One table with a column for each track."""
    cell = cell_of_outline if table == "outlines" else cell_of_box
    lines = [f"| Region | {' | '.join(TRACKS)} |", "|---|" + "---|" * len(TRACKS)]
    for name in regions:
        stored = rows_by_track(table, name, min_elevation)
        lines.append(f"| {name} | {' | '.join(cell(stored[track]) for track in TRACKS)} |")
    return "\n".join([ELEVATIONS[min_elevation], "", *lines])


def sizes(table: str, row: Row) -> str:
    """The band's minimum, and the design's size if it is smaller. Bold if it still is 1 km higher."""
    if not is_saving(row):
        return row["band_sats"]
    text = f"{row['band_sats']} → {row['regional_sats']}"
    saving = SAVINGS[table, row["region"], row["min_elevation_deg"], row["track"]]
    if saved(saving, 1) == 0:
        return f"{text} †"
    return f"**{text}**{' ‡' if 2 * saved(saving, 1) <= saved(saving) else ''}"


def cell_of_box(row: Row) -> str:
    """One cell of "The cases"."""
    return f"{sizes('cases', row)}{MARKS[OnTrack(row['on_track'])]} ({row['lower_bound']})"


def cell_of_outline(row: Row) -> str:
    """One cell of "The outline of a country"."""
    at_most = ""
    if row["walkers_save_at_most"] != row["saved_sats"]:
        at_most = f"; ≤ {row['walkers_save_at_most']}"
    is_open = " ᵘ" if row["num_undecided_layouts"] != "0" else ""
    return f"{sizes('outlines', row)}{is_open} ({row['lower_bound']}{at_most})"


def best_saving(table: str, region: str) -> Row | None:
    """The design of a region that saves the largest share of the band's minimum 5 km higher."""
    rows = [row for key, row in SAVINGS.items() if key[:2] == (table, region)]
    return max(rows, key=lambda row: saved(row, 5) / int(row["band_sats_5_km_higher"]), default=None)


def opening_table() -> str:
    """The best case of each region."""
    names = (
        "Region",
        "Satellites for the region, and for its band at the same height",
        "Saves",
        "Saves against the band 5 km higher",
        "The band needs no more",
        "Flown with SGP4",
    )
    lines = [f"| {' | '.join(names)} |", "|---|" + "---|" * 5]
    for table, region, title in OPENING:
        row = best_saving(table, region)
        if row is None:
            lines.append(f"| {title} | as many | 0 | 0 | – | – |")
            continue
        seen = "no gap found" if holds_with_sgp4(row) else "has gaps"
        lines.append(
            f"| {title} | {row['regional_sats']} and {row['band_sats']} ({in_degrees(row)}, {row['track']}, "
            f"{at_km(row)} km) | {share(row, 0)} | {share(row, 5)} | {row['km_higher']} km higher | {seen} |"
        )
    return "\n".join(lines)


def share(row: Row, km_higher: int) -> str:
    """Satellites saved against the band so much higher, and what share of its minimum that is."""
    band = int(row["band_sats"] if km_higher == 0 else row[f"band_sats_{km_higher}_km_higher"])
    return f"{saved(row, km_higher)} ({100 * saved(row, km_higher) / band:.0f} %)"


def edges_table() -> str:
    """The band's minimum for fewer and fewer latitudes."""
    names = ("All", "1° less in the south", "2°", "4°", "6°", "8°", "10°", "2° less in the north", "4°")
    lines = [f"| Region | Track | Elevation | {' | '.join(names)} |", "|---|" + "---|" * 11]
    for region in ("Greenland", "The paper's region"):
        for track in ("15/1", "13/1"):
            for min_elevation in ELEVATIONS:
                of_row = [
                    edge
                    for edge in EDGES
                    if (edge["region"], edge["min_elevation_deg"], edge["track"])
                    == (region, min_elevation, track)
                ]
                cells = " | ".join(edge["band_sats"] for edge in of_row[: len(names)])
                lines.append(f"| {region} | {track} | {in_degrees(of_row[0])} | {cells} |")
    return "\n".join(lines)


def without_far_end(region: str) -> list[tuple[Row, str]]:
    """The designs for an outline that save satellites, each with the band's minimum without the far end."""
    found = []
    for key, row in SAVINGS.items():
        if key[:2] == ("outlines", region):
            of_row = [
                edge["band_sats"]
                for edge in EDGES
                if (region, edge["min_elevation_deg"], edge["track"]) == (edge["region"], *key[2:])
            ]
            found.append((row, of_row[-1]))
    return found


def far_ends_table() -> str:
    """Each design for an outline beside the band with and without the end that costs most."""
    names = ("Region", "Track", "Elevation", "Its band", "The outline", "The band without the end", "The end")
    lines = [f"| {' | '.join(names)} |", "|---|" + "---|" * 6]
    for region, end in LEFT_OUT.items():
        for row, without in without_far_end(region):
            lines.append(
                f"| {region} | {row['track']} | {in_degrees(row)} | {row['band_sats']} "
                f"| {row['regional_sats']} | {without} | {end} |"
            )
    return "\n".join(lines)


def smallest_table() -> str:
    """The rows in which the smallest design of a track is one for the region and not for its band."""
    boxes = {
        (row["region"], row["min_elevation_deg"], row["track"]): row
        for row in SMALLEST
        if row["table"] == "cases"
    }
    lines = ["| Region | Elevation | Track | For the region | Its box |", "|---|---|---|---|---|"]
    for row in SMALLEST:
        if row["serves_whole_band"] == "True" or row["table"] not in ("cases", "outlines"):
            continue
        title = row["region"]
        if title in OUTLINES:
            title += ", outline" if row["table"] == "outlines" else ", box"
        box = boxes.get((row["region"], row["min_elevation_deg"], row["track"]))
        has_box = row["table"] == "outlines" and box is not None
        beside = f"{box['smallest_sats']} ({at_km(box)})" if has_box else "–"
        lines.append(
            f"| {title} | {in_degrees(row)} | {row['track']} | {row['smallest_sats']} ({at_km(row)}) "
            f"| {beside} |"
        )
    return "\n".join(lines)

"""docs/regional_designs.md says what the stored tables say."""

import pytest

from tests.synthesis.regional.stored_rows import NAMED_AT_THE_TOP, ROWS, SMALLEST
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.regional_designs import TABLES
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.synthesis.regional.cases import REGIONS, OnTrack
from walkersim.synthesis.regional.outlines import OUTLINES
from walkersim.synthesis.regional.savings import LATER_DAY

DOCUMENT = REPOSITORY / "docs/regional_designs.md"
TRACKS_IN_DOCUMENT = ("15/1", "14/1", "41/3", "27/2", "13/1", "12/1")
MARKS = {OnTrack.YES: "", OnTrack.STAR: " ˢ", OnTrack.GAP: " ᵍ", OnTrack.UNDECIDED: " ᵘ"}


ELEVATIONS = {"20.0": "Minimum elevation 20°:", "25.0": "Minimum elevation 25°:"}


def rows_by_track(table: str, region: str, min_elevation: str) -> dict[str, dict[str, str]]:
    """The stored rows of one line of a table of the document."""
    return {
        row["track"]: row
        for name, row in ROWS
        if name == table and row["region"] == region and row["min_elevation_deg"] == min_elevation
    }


def cells_in_document(heading: str, min_elevation: str, name: str) -> list[str]:
    """The cells of a line of the document, without its name and, for the boxes, without its width."""
    text = DOCUMENT.read_text(encoding="utf-8")
    section = text[text.index(f"\n## {heading}\n") :]
    lines = section[section.index(ELEVATIONS[min_elevation]) :].splitlines()
    line = next(line for line in lines if line.startswith(f"| {name} |"))
    return [cell.strip() for cell in line.split("|")[2:-1]][-len(TRACKS_IN_DOCUMENT) :]


@pytest.mark.parametrize("min_elevation", ELEVATIONS)
def test_the_document_has_the_stored_numbers(min_elevation):
    for name in REGIONS:
        stored = rows_by_track("cases", name, min_elevation)
        expected = [cell_of(stored[track]) for track in TRACKS_IN_DOCUMENT]
        assert cells_in_document("The cases", min_elevation, name) == expected
    for name in OUTLINES:
        stored = rows_by_track("outlines", name, min_elevation)
        expected = [outline_cell_of(stored[track]) for track in TRACKS_IN_DOCUMENT]
        assert cells_in_document("The outline of a country", min_elevation, name) == expected
    smallest = {
        (row["table"], row["region"], row["track"]): row
        for row in SMALLEST
        if row["min_elevation_deg"] == min_elevation
    }
    for table, name, title in rows_of_smallest():
        expected = [smallest_cell_of(smallest[(table, name, track)]) for track in TRACKS_IN_DOCUMENT]
        assert cells_in_document("The smallest design of each track", min_elevation, title) == expected


def test_the_document_says_what_the_tables_say():
    text = " ".join(DOCUMENT.read_text(encoding="utf-8").split())
    for sentence in (*sentences_from_the_tables(), *sentences_of_outlines()):
        assert sentence in text, sentence


def rows_of_smallest() -> list[tuple[str, str, str]]:
    """Table, region and name of each line of the document's smallest designs."""
    boxes = [("cases", name, f"{name}, box" if name in OUTLINES else name) for name in REGIONS]
    return boxes + [("outlines", name, f"{name}, outline") for name in OUTLINES]


def cell_of(row: dict[str, str]) -> str:
    """One cell of the tables of the document."""
    return f"{_sizes(row)}{MARKS[OnTrack(row['on_track'])]} ({row['lower_bound']})"


def outline_cell_of(row: dict[str, str]) -> str:
    """The same for the outlines, with what is not decided."""
    at_most = ""
    if row["walkers_save_at_most"] != row["saved_sats"]:
        at_most = f"; ≤ {row['walkers_save_at_most']}"
    is_open = " ᵘ" if row["num_undecided_layouts"] != "0" else ""
    return f"{_sizes(row)}{is_open} ({row['lower_bound']}{at_most})"


def smallest_cell_of(row: dict[str, str]) -> str:
    """Satellites and height; bold for a design that serves the region and not its band."""
    sizes = row["smallest_sats"] if row["status"] == "proven smallest" else f"{row['smallest_sats']} ᵘ"
    if row["serves_whole_band"] == "False":
        sizes = f"**{sizes}**"
    return f"{sizes} ({float(row['orbit_height_km']):.0f})"


def _sizes(row: dict[str, str]) -> str:
    band, regional = row["band_sats"], row["regional_sats"]
    return f"**{band} → {regional}**" if band != regional else band


def sentences_from_the_tables() -> list[str]:
    """What the text of the document says of `savings.csv` and the smaller tables."""
    savings = {
        (row["region"], row["min_elevation_deg"], row["track"]): row
        for row in read_rows(TABLES / "savings.csv")
        if row["table"] != "outlines"
    }
    hold = [row for row in savings.values() if holds_with_sgp4(row)]
    higher_km = [int(row["km_higher"]) for row in savings.values()]
    place, _, denmark, new_zealand = (savings[key] for key in NAMED_AT_THE_TOP)
    as_few = [
        row for row in savings.values() if int(row["band_sats_above_90_deg"]) <= int(row["regional_sats"])
    ]
    one_per_plane = [row for row in savings.values() if row["band_planes"] == row["band_sats"]]
    (cut_off,) = [
        row
        for table, row in ROWS
        if (table, row["region"], row["min_elevation_deg"], row["track"])
        == ("cases", "The paper's region", "20.0", "41/3")
    ]
    widths = {
        float(row["latitude_deg"]): float(row["west_to_east_deg"])
        for row in read_rows(TABLES / "outline_widths.csv")
        if row["country"] == "Greenland"
    }
    wide = [latitude for latitude, width in widths.items() if width >= 24]
    assert len(wide) == round((max(wide) - min(wide)) * 10) + 1  # no narrow latitude between them
    return [
        f"**{len(hold)} of the {len(savings)} designs for boxes and places that save satellites also hold on "
        "more real orbits**",
        f"needs no more than the regional design is {min(higher_km)} to {max(higher_km)} km higher",
        f"{new_zealand['km_higher']} km for the 226 satellites of New Zealand",
        f"{place['km_higher']} km for the 81 of the place at 55°",
        f"{denmark['km_higher']} km for Denmark's 35",
        f"In {len(as_few)} of the {len(savings)} cases of boxes and places the band needs no more",
        f"In {len(one_per_plane)} of the {len(savings)} cases the band's minimum has that too",
        f"{place['regional_planes']} planes and {place['band_planes']} for the place at 55°, "
        f"{new_zealand['regional_planes']} and {new_zealand['band_planes']}, "
        f"{denmark['regional_planes']} and {denmark['band_planes']}",
        f"The {cut_off['lower_bound']} for the paper's region on 41/3",
        f"For the track at any height the bound is {cut_off['lower_bound_of_track']}",
        f"Greenland is {widths[60.0]:g}° wide at 60° north and wider than 24° only from {min(wide):g}° to "
        f"{max(wide):g}° north",
    ]


def holds_with_sgp4(row: dict[str, str]) -> bool:
    """Whether a design of `savings.csv` left no gap in the test with SGP4."""
    return min(float(row["sgp4_spare_deg_day_0"]), float(row[f"sgp4_spare_deg_day_{LATER_DAY}"])) >= 0


def sentences_of_outlines() -> list[str]:
    """What the text says of the outlines, of the latitudes that decide, and of the smallest of each track."""
    savings = {
        (row["region"], row["min_elevation_deg"], row["track"]): row
        for row in read_rows(TABLES / "savings.csv")
        if row["table"] == "outlines"
    }
    higher_km = [int(row["km_higher"]) for row in savings.values()]
    greenland = savings[("Greenland", "20.0", "15/1")]
    at_15, at_14 = (savings[("New Zealand", "25.0", track)] for track in ("15/1", "14/1"))
    below_deg = -min(float(greenland[name]) for name in greenland if name.startswith("sgp4"))
    above_90 = sum(float(row["inclination_deg"]) > 90 for row in SMALLEST)
    proven = [row for row in SMALLEST if row["status"] == "proven smallest"]
    fewer = [row for row in SMALLEST if int(row["band_sats"]) < int(row["smallest_sats"])]
    of_region = [row for row in SMALLEST if row["serves_whole_band"] == "False"]
    star_fewer = [row for row in SMALLEST if int(row["star_sats_at_90_deg"]) < int(row["smallest_sats"])]
    return [
        f"{at_15['regional_sats']} satellites where the band needs {at_15['band_sats']} at "
        f"{float(at_15['orbit_height_km']):.0f} km, and {at_14['regional_sats']} where it needs "
        f"{at_14['band_sats']} at {float(at_14['orbit_height_km']):.0f} km",
        f"{greenland['regional_sats']} satellites serve its outline where the band needs "
        f"{greenland['band_sats']} (5 %, {float(greenland['orbit_height_km']):.0f} km)",
        f"Of the {len(savings)} designs for outlines {sum(map(holds_with_sgp4, savings.values()))} hold",
        f"its worst elevation is {below_deg:.2f}° below the limit",
        f"For outlines it is {min(higher_km)} to {max(higher_km)} km: {greenland['km_higher']} km for the "
        f"105 of Greenland, {at_15['km_higher']} km for the 198 of New Zealand and {at_14['km_higher']} km "
        "for its 85",
        f"{len(proven)} of the {len(SMALLEST)} are proven",
        f"({above_90} of {len(SMALLEST)} rows)",
        f"In {len(of_region)} rows it is a design for the region",
        f"In {len(fewer)} rows the band needs fewer at that height",
        f"In {len(star_fewer)} rows",
    ]


def test_the_edges_in_the_document_are_those_of_the_table():
    edges = read_rows(TABLES / "edges.csv")
    assert all(row["is_proven"] == "True" for row in edges)
    for name in ("Greenland", "The paper's region"):
        for track in ("15/1", "13/1"):
            for min_elevation in ELEVATIONS:
                sizes = [
                    row["band_sats"]
                    for row in edges
                    if (row["region"], row["track"], row["min_elevation_deg"]) == (name, track, min_elevation)
                ]
                line = f"| {name} | {track} | {float(min_elevation):.0f}° | {' | '.join(sizes)} |"
                assert line in DOCUMENT.read_text(encoding="utf-8")


def test_the_strips_that_a_design_covers_at_all_longitudes():
    """The latitudes that the document names, and that the strips of the region themselves are covered."""
    rows = read_rows(TABLES / "gap_latitudes.csv")
    assert all(float(row["margin_deg"]) >= 0 for row in rows)
    named = {
        ("Greenland", "15/1", "20.0"): [(59.8, 60.3)],
        ("Indonesia", "15/1", "20.0"): [(-11.0, -10.5)],
        ("Indonesia", "14/1", "25.0"): [(-11.0, -10.0)],
        ("New Zealand", "15/1", "25.0"): [(-43.1, -40.6), (-38.6, -34.4)],
        ("New Zealand", "14/1", "25.0"): [(-52.6, -52.1), (-51.1, -50.6), (-44.1, -34.4)],
        ("Denmark", "12/1", "25.0"): [(57.6, 57.8)],
    }
    for key, expected in named.items():
        open_strips = [
            (float(row["south_deg"]), float(row["north_deg"]))
            for row in rows
            if (row["region"], row["track"], row["min_elevation_deg"]) == key
            and float(row["margin_at_all_longitudes_deg"]) < 0
        ]
        joined = open_strips[:1]
        for south_deg, north_deg in open_strips[1:]:
            if joined[-1][1] == south_deg:
                joined[-1] = (joined[-1][0], north_deg)
            else:
                joined.append((south_deg, north_deg))
        assert joined == expected

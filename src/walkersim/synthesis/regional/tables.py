"""The answers of a regional search as rows of tables."""

import math

from walkersim.exact_coverage.region_check import Area, Region, StackOfStrips
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.band_minimum import BandSearch
from walkersim.synthesis.regional.cases import REGIONS, CaseAnswer, IrregularAnswer, PLACE_WEST_deg
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.outlines import outline

ABOUT_CASES = (
    "One region on one repeating track: a Walker Delta that serves it, the band's minimum at its height, a "
    "lower bound, and the smallest irregular design found with the band's minimum at its own."
)
ABOUT_SAVINGS = (
    "One regional design that saves satellites: planes, how much higher the band needs as few, and how much "
    "the worst elevation with SGP4 is above the limit."
)
ABOUT_OUTLINES = (
    "One region by its outline (a stack of strips of latitude) on one repeating track: a Walker Delta that "
    "serves it, the band's minimum at its height, a lower bound, and the band's minimum for the latitudes "
    "at which the strips are as wide as the distance between crossings of the track."
)
ABOUT_SMALLEST = (
    "One row of another table: the smallest Walker Delta that serves the region from that track, over all "
    "inclinations from 0 to 180 degrees, and the band's minimum at its height."
)
ABOUT_EDGES = (
    "The band's minimum at the height of a row of outlines.csv, for its latitudes and for fewer of them."
)
ABOUT_GAP_LATITUDES = (
    "One strip of latitude of a design of outlines.csv that saves satellites: its proven lowest margin in "
    "the longitudes of the region, and in all longitudes."
)
ABOUT_KINDS = (
    "One design of cases.csv or outlines.csv that saves satellites: the latitudes at which it has a gap at "
    "some longitude, the longest range without, and the band's minimum for just that range at its height."
)
ABOUT_STEPS = (
    "The band's minimum at heights about that of a design of outlines.csv that saves satellites, the "
    "greatest height first."
)
ABOUT_SATELLITES = (
    "The satellites of each irregular design, as degrees at phase 0: ascending node counted from Greenwich, "
    "and place along the orbit counted from the node."
)


def case_row(name: str, region: Area, track: RepeatingTrack, answer: CaseAnswer) -> Row:
    """Return the row of `cases.csv` for one answer."""
    band, design = answer.band, answer.design or answer.band.design
    south_deg, north_deg = region.latitude_range_deg
    saved = band.num_sats - design.num_sats
    return {
        "region": name,
        "south_deg": south_deg,
        "north_deg": north_deg,
        "width_deg": round(region.width_deg, 6),
        "min_elevation_deg": region.min_elevation_deg,
        "track": str(track),
        "orbit_height_km": round(band.design.orbit_height_km, 1),
        "band_sats": band.num_sats,
        "regional_sats": design.num_sats,
        "kind": band.design.kind if answer.design is None else "delta",
        "walker": design.walker_notation,
        "inclination_deg": design.inclination_deg,
        "first_node_deg": "" if answer.design is None else answer.design.first_node_deg,
        "margin_deg": "" if answer.margin_deg is None else rounded_down(answer.margin_deg, 4),
        "on_track": str(answer.on_track),
        "num_tracks": "" if answer.design is None else answer.design.num_tracks,
        "saved_sats": saved,
        "saved_pct": round(100 * saved / band.num_sats, 1),
        "lower_bound": math.ceil(answer.lower_bound),
        "lower_bound_of_track": math.ceil(answer.lower_bound_of_track),
        "walkers_save_at_most": answer.walkers.saves_at_most,
        "band_is_proven": band.is_proven,
        "num_heights_undecided": answer.num_heights_undecided,
        "num_undecided_layouts": len(answer.walkers.undecided),
        "can_spare_a_satellite": {True: "yes", False: "no", None: ""}[answer.can_spare_one],
        **_irregular_columns(answer.irregular),
    }


def outline_row(name: str, region: StackOfStrips, track: RepeatingTrack, answer: CaseAnswer) -> Row:
    """Return the row of `outlines.csv` for one answer."""
    row = {
        column: value
        for column, value in case_row(name, region, track, answer).items()
        if column != "can_spare_a_satellite" and not column.startswith("irregular_")
    }
    row["narrowest_deg"] = round(region.narrowest_deg, 1)
    wide = wide_latitudes(region, track)
    south_deg, north_deg, wide_sats = "", "", ""
    if wide is not None:
        south_deg, north_deg = wide.latitude_range_deg
        wide_sats = BandSearch(wide).at(answer.band.design.orbit_height_km * 1e3).num_sats
    return {**row, "wide_from_deg": south_deg, "wide_to_deg": north_deg, "band_sats_of_wide": wide_sats}


def wide_latitudes(region: StackOfStrips, track: RepeatingTrack) -> Region | None:
    """Return the band of latitudes in which every strip is as wide as the distance between crossings of the
    track, so that what serves the region from the track serves that band. Of several it is the tallest, and
    None if no strip is so wide."""
    bands, edge_deg = [], None
    for strip in region.strips:
        south_deg, north_deg = strip.latitude_range_deg
        if strip.width_deg < track.crossing_distance_deg:
            edge_deg = None
        elif edge_deg == south_deg:
            bands[-1] = (bands[-1][0], north_deg)
            edge_deg = north_deg
        else:
            bands.append((south_deg, north_deg))
            edge_deg = north_deg
    if not bands:
        return None
    return Region(max(bands, key=lambda band: band[1] - band[0]), (-180.0, 180.0), region.min_elevation_deg)


def _irregular_columns(irregular: IrregularAnswer | None) -> Row:
    """Return the columns of the irregular design, empty if none was looked for or found."""
    names = (
        "sats",
        "orbit_height_km",
        "inclination_deg",
        "sats_per_train",
        "margin_deg",
        "band_sats",
        "saved_sats",
    )
    values = [""] * len(names)
    if irregular is not None:
        design = irregular.design
        values = [
            design.num_sats,
            round(design.orbit_height_m / 1e3, 1),
            design.inclination_deg,
            design.sats_per_train,
            rounded_down(design.margin_deg, 4),
            irregular.band_sats,
            irregular.band_sats - design.num_sats,
        ]
    return {f"irregular_{name}": value for name, value in zip(names, values, strict=True)}


def rounded_down(angle_deg: float, decimals: int) -> float:
    """Return an angle with so many decimals that is not greater, for a margin that must not be overstated."""
    return math.floor(angle_deg * 10**decimals) / 10**decimals


def satellite_rows(name: str, region: Area, answer: CaseAnswer) -> list[Row]:
    """Return the rows of `cases_irregular.csv` or `places_irregular.csv` for one answer, one for each
    satellite."""
    if answer.irregular is None:
        return []
    design = answer.irregular.design
    return [
        {
            "region": name,
            "width_deg": round(region.width_deg, 6),
            "min_elevation_deg": region.min_elevation_deg,
            "track": str(design.track),
            "inclination_deg": design.inclination_deg,
            "node_deg": round(math.degrees(orbit.ascending_node_rad), 9),
            "along_orbit_deg": round(math.degrees(orbit.argument_of_latitude_rad), 9),
        }
        for orbit in design.orbits
    ]


def is_saving(row: dict[str, str]) -> bool:
    """Return whether the design of a stored row has fewer satellites than the band's minimum."""
    return int(row["saved_sats"]) > 0


def track_of(row: dict[str, str]) -> RepeatingTrack:
    """Return the track of a stored row."""
    return RepeatingTrack(*map(int, row["track"].split("/")))


def region_of(table: str, row: dict[str, str]) -> Area:
    """Return the region of a row of one of the tables of questions: `cases`, `places`, `widths`, `outlines`.
    Single places and pieces of a parallel begin at `PLACE_WEST_deg`."""
    if table == "outlines":
        return outline(row["region"], float(row["min_elevation_deg"]))
    west_deg = REGIONS[row["region"]][1][0] if row["region"] in REGIONS else PLACE_WEST_deg
    return Region(
        (float(row["south_deg"]), float(row["north_deg"])),
        (west_deg, west_deg + float(row["width_deg"])),
        float(row["min_elevation_deg"]),
    )


def design_of(row: dict[str, str]) -> RegionalWalker:
    """Return the Walker Delta of a stored row that flies on the track."""
    num_sats, num_planes, phasing = map(int, row["walker"].split("/"))
    return RegionalWalker(
        track_of(row),
        num_planes,
        num_sats // num_planes,
        phasing,
        float(row["inclination_deg"]),
        float(row["first_node_deg"]),
    )

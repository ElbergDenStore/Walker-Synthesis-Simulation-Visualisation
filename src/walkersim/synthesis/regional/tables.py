"""The answers of a regional search as rows of tables."""

import math

from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import Row
from walkersim.synthesis.regional.cases import CaseAnswer, IrregularAnswer

ABOUT_CASES = (
    "One region on one repeating track: the smallest regional Walker Delta, the band's minimum at its "
    "height, a lower bound, and the smallest irregular design found with the band's minimum at its own."
)
ABOUT_SATELLITES = (
    "The satellites of each irregular design, as degrees at phase 0: ascending node counted from Greenwich, "
    "and place along the orbit counted from the node."
)


def case_row(name: str, region: Region, track: RepeatingTrack, answer: CaseAnswer) -> Row:
    """Return the row of `cases.csv` for one answer."""
    band, design = answer.band, answer.smallest or answer.band.design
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
        "kind": band.design.kind if answer.smallest is None else "delta",
        "walker": design.walker_notation,
        "inclination_deg": design.inclination_deg,
        "first_node_deg": "" if answer.smallest is None else answer.smallest.first_node_deg,
        "margin_deg": "" if answer.margin_deg is None else math.floor(answer.margin_deg * 1e4) / 1e4,
        "num_tracks": "" if answer.smallest is None else answer.smallest.num_tracks,
        "saved_sats": saved,
        "saved_pct": round(100 * saved / band.num_sats, 1),
        "lower_bound": math.ceil(answer.lower_bound),
        "walkers_save_at_most": answer.walkers.saves_at_most,
        "band_is_proven": band.is_proven,
        "num_heights_undecided": answer.num_heights_undecided,
        "num_undecided_layouts": len(answer.walkers.undecided),
        "can_spare_a_satellite": {True: "yes", False: "no", None: ""}[answer.can_spare_one],
        **_irregular_columns(answer.irregular),
    }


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
            math.floor(design.margin_deg * 1e4) / 1e4,
            irregular.band_sats,
            irregular.band_sats - design.num_sats,
        ]
    return {f"irregular_{name}": value for name, value in zip(names, values, strict=True)}


def satellite_rows(name: str, region: Region, answer: CaseAnswer) -> list[Row]:
    """Return the rows of `irregular_designs.csv` for one answer, one for each satellite."""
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

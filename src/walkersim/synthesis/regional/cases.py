"""The regions, tracks and elevations of docs/regional_designs.md, and the answer for one of them."""

from dataclasses import dataclass

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.region_check import Region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.regional.band_minimum import BandMinimum, BandSearch
from walkersim.synthesis.regional.designs import RegionalWalker
from walkersim.synthesis.regional.irregular import IrregularDesign, can_spare_a_satellite, search_irregular
from walkersim.synthesis.regional.larger_margin import proven_margin_deg, with_larger_margin
from walkersim.synthesis.regional.share_bound import ShareBound
from walkersim.synthesis.regional.simulated_check import uncovered_samples
from walkersim.synthesis.regional.walker_search import BandOnTrack, CELL_deg, WalkerAnswer, search_walkers

REGIONS = {
    "Greenland": ((59.8, 83.6), (-72.9, -11.3)),
    "Nordic countries to the Pole": ((54.6, 90.0), (-72.9, 33.7)),
    "The paper's region": ((54.583333333333336, 83.66666666666667), (-73.16666666666667, 33.5)),
    "New Zealand": ((-52.6, -34.4), (165.9, 178.6)),
    "Denmark": ((54.6, 57.8), (8.0, 15.2)),
    "Uganda": ((-1.5, 4.3), (29.5, 35.1)),
    "Indonesia": ((-11.0, 6.0), (95.1, 141.1)),
    "One place at 55° north": ((55.0, 55.0), (10.0, 10.0)),
    "One place at 35° north": ((35.0, 35.0), (10.0, 10.0)),
}
"""Latitudes and longitudes in degrees. The latitudes are those of the website's places
(`web/data/places.csv`), the longitudes come from the same outlines (Natural Earth, 1:50 million) and are
rounded outwards to 0.1 degrees in the same way. New Zealand is without the Chatham Islands, which would take
it across the 180th meridian to 184. The Nordic countries reach from Greenland to Svalbard. The longitude of
the single places does not matter."""

TRACKS = (
    *(RepeatingTrack(turns) for turns in (15, 14, 13, 12)),
    RepeatingTrack(27, 2),
    RepeatingTrack(41, 3),
)
"""All that close after one day between 400 and 2000 km, and one each of two and three days near 1000 km."""
MOST_TRIES = 5
"""Heights at which the band's minimum is asked for a design that flies on the track itself."""
MIN_ELEVATIONS_deg = (20.0, 25.0)


@dataclass(frozen=True)
class IrregularAnswer:
    """An irregular design beside the band's minimum at its height."""

    design: IrregularDesign
    band_sats: int


@dataclass(frozen=True)
class CaseAnswer:
    """What was found for one region on one track."""

    walkers: WalkerAnswer
    smallest: RegionalWalker | None
    """The smallest Walker Delta for the region: the one that saves most against the band's minimum at its
    height, or the band's own design, flown on the track. None if the band's design is not known to cover
    from this track, as a Walker Star. It serves the region all the same, without a track that repeats."""
    band: BandMinimum
    """At the height of `smallest`, or its own."""
    margin_deg: float | None
    """Proven of `smallest`: by what angle every footprint could shrink, seen from the Earth's centre. None if
    the check has shown that it covers, but not with how much to spare."""
    num_heights_undecided: int
    """Of the heights at which the band's minimum was asked along the track: where a smaller layout was too
    close to call, so that the minimum may be smaller than the number used."""
    lower_bound: float
    """No constellation on this track with one inclination, as high as `smallest` or lower, has fewer."""
    can_spare_one: bool | None
    """Whether the region can do without one satellite of `smallest`. None if that is not known."""
    irregular: IrregularAnswer | None


def answer_case(track: RepeatingTrack, region: Region, with_irregular: bool) -> CaseAnswer:
    """Search one region on one track. Every design in the answer is proven and was also simulated."""
    bound = ShareBound(track, region)
    band = BandOnTrack(track, region, bound)
    walkers = search_walkers(track, region, bound, band)
    smallest, at_its_height = _smallest(track, region, walkers, band)
    irregular = _best_irregular(track, region, bound, band) if with_irregular else None
    for design in (smallest, irregular and irregular.design):
        if design is not None and uncovered_samples(design.orbits, track, region):
            raise ArithmeticError(f"the simulation sees a gap in {design}")
    return CaseAnswer(
        walkers,
        smallest,
        at_its_height,
        None if smallest is None else _margin_deg(smallest, region, walkers.best is not None),
        sum(not minimum.is_proven for minimum in band.minima.values()),
        bound.up_to_height(at_its_height.design.orbit_height_km * 1e3),
        None if smallest is None else can_spare_a_satellite(smallest, region),
        irregular,
    )


def _smallest(
    track: RepeatingTrack, region: Region, walkers: WalkerAnswer, band: BandOnTrack
) -> tuple[RegionalWalker | None, BandMinimum]:
    """Return the smallest design for the region and the band's minimum at its height."""
    if walkers.best is not None:
        first = walkers.best
        design = with_larger_margin(first.design, region)
        at_its_height = BandSearch(region).at(design.orbit_height_m)
        # Another inclination is another height, at which the band may need fewer satellites.
        if at_its_height.num_sats == first.band.num_sats:
            return design, at_its_height
        return first.design, first.band
    of_band = band.on_its_own_track()
    for _ in range(MOST_TRIES):
        design = _flown_on_track(track, region, of_band)
        if design is None:
            break
        at_its_height = BandSearch(region).at(design.orbit_height_m)
        if at_its_height.num_sats == design.num_sats:
            return design, at_its_height
        of_band = at_its_height  # its track repeats a little higher, where one of fewer satellites covers
    return None, of_band


def _margin_deg(design: RegionalWalker, region: Region, is_for_the_region: bool) -> float | None:
    """Return the proven margin of a design. That of a design for the band is the margin in the band, which a
    region as wide as its tracks are apart has too, and a narrower one or more."""
    if is_for_the_region:
        margin_deg = proven_margin_deg(design, region)
    else:
        zone = ZoneRequirement(region.latitude_range_deg, region.min_elevation_deg)
        margin_deg = check_exactly(design.as_band_design(), zone).margin_lower_bound_deg
    return margin_deg if margin_deg >= 0 else None


def _flown_on_track(track: RepeatingTrack, region: Region, minimum: BandMinimum) -> RegionalWalker | None:
    """Return the band's design at the height at which its own track repeats, if it is a Delta and proven to
    cover the region there."""
    found = minimum.design
    if found.kind == "star":
        return None
    numbers = (found.num_planes, found.sats_per_plane, int(found.phasing))
    design = RegionalWalker(track, *numbers, found.inclination_deg, first_node_deg=0.0)
    worst = design.worst_point(region, tolerance_deg=1.0, stop_at_gap=True)
    return design if worst.lower_bound >= 0 else None


def _best_irregular(
    track: RepeatingTrack, region: Region, bound: ShareBound, band: BandOnTrack
) -> IrregularAnswer | None:
    """Search irregular designs at the inclination below 90 degrees where the lower bound leaves most to save
    against the band, and at the one above."""

    def room(inclination_deg: int) -> float:
        fewest = max(
            bound.between(inclination_deg - CELL_deg, inclination_deg),
            bound.between(inclination_deg, inclination_deg + CELL_deg),
        )
        return fewest / band.minima[inclination_deg].num_sats

    answers = []
    between_cells = [
        border for border in band.minima if border in band.cells and border - CELL_deg in band.cells
    ]
    for is_below_90 in (True, False):
        choices = [border for border in between_cells if (border < 90) is is_below_90]
        if not choices:
            continue
        inclination_deg = min(choices, key=room)
        design = search_irregular(track, region, float(inclination_deg))
        if design is not None:
            answers.append(IrregularAnswer(design, band.minima[inclination_deg].num_sats))
    return max(
        answers,
        key=lambda found: (found.band_sats - found.design.num_sats, -found.design.num_sats),
        default=None,
    )


def place_at(latitude_deg: float, width_deg: float, min_elevation_deg: float) -> Region:
    """Return a piece of a parallel, or a single place if the width is 0."""
    return Region((latitude_deg, latitude_deg), (10.0, 10.0 + width_deg), min_elevation_deg)


def region_named(name: str, min_elevation_deg: float) -> Region:
    """Return one of `REGIONS`."""
    return Region(*REGIONS[name], min_elevation_deg)

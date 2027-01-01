"""Which constellations are tested with SGP4: a grid around those that are proven for perfect circles.

The proof of this package is for circles of one height (`config/exact_search.py`). With SGP4, the usual model
of real satellites, coverage can only be looked for at many places and moments, by a sampled grid search
(`walkersim synthesize grid`), and such a search costs what its grid costs. So the grid is small and lies
where the answer must be. It is still a search and not a confirmation: it goes past the proven answer on every
side by more than SGP4 was seen to move it. What lies outside is not tested, and the answer says so.

**What SGP4 changes.** Read as in `propagation.sgp4_propagator`, without air drag, it makes a satellite fly up
to 7.5 km lower than designed over the northernmost part of its orbit, and up to 7.5 km higher over the
southernmost part. All planes drift at the same rate, so the satellites keep their places among each other.
At a minimum elevation of 20 degrees, 7.5 km are 0.08 degrees of the radius of a footprint from 1000 km, and
0.12 from 550 km: 1 and 2 percent of its area. So a band in the north needs a few satellites more than on
circles, and one in the south may do with fewer. The two sides are not alike, as they are on circles.

**How far the grid goes**, for each kind of constellation around the smallest proven one of its kind:

- *Fewer satellites*: from 10 percent below. In the south a smaller design can pass, and anywhere a sampled
  test can overlook a shallow gap. Designs come in lumps, so 2 percent of area can be more in satellites: the
  most that was seen is 95 in place of 100 (Stars for the land around the South Pole from 30 degrees upwards).
- *More satellites*: up to 25 percent above. That is no more than an end. The search goes from the fewest
  satellites upwards and stops at the first number that passes, so what lies above costs nothing.
- *Planes*: every number up to 25, as in the published paper, or up to that of the smallest proven design if
  it has more. Of the smallest size that passes, the search takes the fewest planes, as the proven one does.
  (Of its kind: the grid of the other kind, if it comes second, is searched for fewer satellites only.)
- *Inclination* of a Walker Delta: 5 degrees to either side of the proven designs of these sizes, in steps of
  an eighth of a degree. A layout that covers with a margin of m degrees still covers up to m degrees of
  inclination away, because no satellite moves further than its plane is turned. So whatever covers with SGP4
  and has more than 0.0625 degrees to spare then is in the grid at an inclination that covers. One with less
  can fall between two steps, and then a larger design is the answer. The 5 degrees are measured: in seven
  grids that were far wider, every layout that passed did so at an inclination within 4.7 degrees of the
  proven ones (docs/server.md).
- *Distance between the planes* of a Walker Star, which is polar as in the search for circles: a seam from
  half as wide as the other distances to an eighth wider than them, in steps of half a degree at most. The
  footprints on its two sides share what it changes, so these steps leave out no design with more than 0.125
  degrees to spare.

**When that is too much.** The layouts of the Deltas grow with the number of planes. If the grid up to 10
percent above the smallest proven size has more than `MOST_DESIGNS`, it goes up to 25 planes only.
"""

import math
from dataclasses import replace

from walkersim.config.synthesis import EvenlySpaced, SynthesisConfig
from walkersim.synthesis.sides import Side, region_on_side
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.search_result import HeightResult, SmallestSearchResult

FEWER_SATELLITES, MORE_SATELLITES = 0.90, 1.25
"""The smallest and the largest size in the grid, as shares of the smallest proven one."""
PLANES_IN_ANY_CASE = 25
INCLINATION_REACH_deg = 5.0
STEPS_PER_DEGREE = 8
"""A power of two, so that the inclinations are exact and short numbers, such as 75.375."""
NARROWEST_SEAM, WIDEST_SEAM, WIDEST_SEAM_STEP = 0.5, 1.125, 0.125
"""As shares of the other distances. Of 134 proven Stars, all had a seam from 0.5 to 1.05."""
SEAM_STEP_deg = 0.5

CONFIRMING_START_TIMES = 20
"""For the last stage of the design that is shown. `sgp4_test.py` says what that covers, and the sentences of
the command and the website take the number from there."""

MOST_DESIGNS = 100_000
SIZES_THAT_COUNT = 1.10
"""The designs are counted up to this share of the smallest proven size. Rarely does the search go further."""


def grid_around(
    search: SmallestSearchResult, kind: str, *, fewer_than: int | None = None, side: Side | None = None
) -> SynthesisConfig | None:
    """Return the grid search with SGP4 around the designs of one kind, "delta" or "star", at the orbit height
    of the smallest design of all.

    None if nothing of this kind is proven to cover there, or if the grid would begin at `fewer_than`
    satellites or more, which somebody has found already. `side` is where the users are, if not in the band
    of the search (`region_to_test_deg`).
    """
    proven = proven_designs(search, kind)
    if not proven:
        return None
    smallest = proven[0]
    fewest_sats = max(math.floor(FEWER_SATELLITES * smallest.num_sats), 1)
    most_sats = math.ceil(MORE_SATELLITES * smallest.num_sats)
    if fewer_than is not None:
        most_sats = min(most_sats, fewer_than - 1)
    if most_sats < fewest_sats:
        return None
    nearby = [design for design in proven if design.num_sats <= MORE_SATELLITES * smallest.num_sats]
    limit = search.config.max_num_planes or math.inf
    grid = SynthesisConfig(
        kind=kind,
        verification="sampled",
        propagator="sgp4",
        orbit_heights_km=(smallest.orbit_height_km,),
        latitude_range_deg=region_to_test_deg(search.config.latitude_range_deg, side),
        min_elevation_deg=search.config.min_elevation_deg,
        num_planes_range=(1, int(min(max(PLANES_IN_ANY_CASE, smallest.num_planes), limit, most_sats))),
        sats_per_plane_range=(1, most_sats),
        min_num_sats=fewest_sats,
        max_num_sats=most_sats,
        target_num_candidates=1,
        stop_at_fewest_planes=True,
        num_confirming_start_times=CONFIRMING_START_TIMES,
        **(
            {"inclination_deg": inclinations(nearby, search.config.inclination_range_deg)}
            if kind == "delta"
            else {
                "inclination_deg": EvenlySpaced(first=90.0, last=90.0, count=1),
                "seam_ratio": seam_ratios(smallest),
            }
        ),
    )
    if num_designs(grid, up_to=SIZES_THAT_COUNT * smallest.num_sats) <= MOST_DESIGNS:
        return grid
    fewer_planes = min(grid.num_planes_range[1], PLANES_IN_ANY_CASE)
    return replace(grid, num_planes_range=(1, fewer_planes))


def kinds_in_order(search: SmallestSearchResult) -> list[str]:
    """Return the kinds with a proven design in the order in which their grids are searched.

    The second grid only looks for fewer satellites than the first has found. The kind that needs fewer on
    circles goes first. But the Stars do, as their grid is so small, wherever it begins no higher than the
    smallest proven Delta: then it may have the answer."""
    smallest = {
        kind: proven[0].num_sats for kind in ("star", "delta") if (proven := proven_designs(search, kind))
    }
    if len(smallest) < 2 or math.floor(FEWER_SATELLITES * smallest["star"]) <= smallest["delta"]:
        return list(smallest)
    return ["delta", "star"]


def proven_designs(search: SmallestSearchResult, kind: str) -> tuple[FoundDesign, ...]:
    """Return the designs of one kind at the orbit height of the smallest of all, the fewest satellites
    first."""
    if search.smallest is None:
        return ()
    height = height_of_answer(search)
    return next((one.designs for one in height.kinds if one.kind == kind), ())


def height_of_answer(search: SmallestSearchResult) -> HeightResult:
    """Return the orbit height of the smallest design of a search that has one."""
    (height,) = [one for one in search.heights if one.orbit_height_km == search.smallest.orbit_height_km]
    return height


def region_to_test_deg(searched_deg: tuple[float, float], side: Side | None) -> tuple[float, float]:
    """Return the latitudes to test. Places in the south are tested there, because SGP4 satellites fly higher
    there. If there are places on both sides, it is the band in the north, where they fly lower and which is
    the harder one of the two."""
    return region_on_side(searched_deg, "south")[0] if side == "south" else searched_deg


def inclinations(nearby: list[FoundDesign], allowed_deg: tuple[float, float]) -> EvenlySpaced:
    """Return the inclinations of the Deltas: around the proven ones, and no others than a person allows."""
    lowest_deg = min(design.inclination_deg for design in nearby) - INCLINATION_REACH_deg
    highest_deg = max(design.inclination_deg for design in nearby) + INCLINATION_REACH_deg
    first_deg = max(math.floor(lowest_deg * STEPS_PER_DEGREE) / STEPS_PER_DEGREE, allowed_deg[0])
    last_deg = min(math.ceil(highest_deg * STEPS_PER_DEGREE) / STEPS_PER_DEGREE, allowed_deg[1])
    count = math.ceil((last_deg - first_deg) * STEPS_PER_DEGREE) + 1
    return EvenlySpaced(first=first_deg, last=last_deg, count=count)


def seam_ratios(smallest: FoundDesign) -> EvenlySpaced:
    """Return the seams of the Stars, as `SynthesisConfig.seam_ratio` has them.

    With planes D degrees apart, the seam is the ratio times D. The step is a power of two, so that the ratios
    are short numbers."""
    distance_deg = smallest.plane_spacing_deg if smallest.num_planes > 1 else 90.0
    step = min(2.0 ** math.floor(math.log2(SEAM_STEP_deg / distance_deg)), WIDEST_SEAM_STEP)
    return EvenlySpaced(
        first=NARROWEST_SEAM, last=WIDEST_SEAM, count=round((WIDEST_SEAM - NARROWEST_SEAM) / step) + 1
    )


def num_designs(grid: SynthesisConfig, up_to: float) -> int:
    """Return how many designs such a grid has with at most `up_to` satellites, those that are too small left
    out. A Delta of P planes has P phasings, a Star one."""
    last = min(grid.max_num_sats, math.floor(up_to))
    num_layouts = 0
    for num_planes in range(1, grid.num_planes_range[1] + 1):
        num_sizes = last // num_planes - (grid.min_num_sats - 1) // num_planes
        num_layouts += num_sizes * (num_planes if grid.kind == "delta" else 1)
    return num_layouts * grid.inclination_deg.count * (grid.seam_ratio.count if grid.seam_ratio else 1)

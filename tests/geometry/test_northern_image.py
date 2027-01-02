"""Places on both sides of the equator are one northern strip, and an exact check agrees."""

import pytest

from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly
from walkersim.geometry.northern_image import northern_image_deg


@pytest.mark.parametrize(
    ("strips", "image"),
    [
        ([(54.6, 57.8)], (54.6, 57.8)),
        ([(-52.6, -34.4)], (34.4, 52.6)),
        ([(54.6, 57.8), (-52.6, -34.4)], (34.4, 57.8)),
        ([(-4.7, 5.5)], (0.0, 5.5)),
        ([(-20.0, 5.0), (30.0, 40.0)], (0.0, 40.0)),
        ([(-90.0, 90.0)], (0.0, 90.0)),
    ],
)
def test_strips_are_put_together_by_their_distance_from_the_equator(
    strips: list[tuple[float, float]], image: tuple[float, float]
) -> None:
    assert northern_image_deg(*strips) == image


@pytest.mark.parametrize("earth_frame", ["equator_of_date", "iau_2006"])
@pytest.mark.parametrize(
    "design",
    [
        Design("delta", 1000e3, 48.0, num_planes=12, sats_per_plane=5, phasing=5),  # the smallest that covers
        Design("delta", 1000e3, 48.0, num_planes=11, sats_per_plane=5, phasing=5),  # with a gap
        Design("star", 1000e3, 90.0, num_planes=6, sats_per_plane=15, phasing=0),
    ],
)
def test_the_south_is_covered_as_the_north_is(design: Design, earth_frame: str) -> None:
    south, north = (
        check_exactly(design, ZoneRequirement(strip, 20.0, earth_frame))
        for strip in ((-52.6, -34.4), (34.4, 52.6))
    )
    assert south.is_covered == north.is_covered
    # Each margin is found to within the tolerance of the search for the worst point.
    assert south.lowest_margin_deg == pytest.approx(north.lowest_margin_deg, abs=1e-3)

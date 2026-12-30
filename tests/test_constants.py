"""The constants describe one consistent WGS84 ellipsoid."""

import pytest

from walkersim.constants import EARTH_FLATTENING, EARTH_RADIUS_EQUATOR_m, EARTH_RADIUS_POLE_m


def test_polar_radius_follows_from_the_flattening() -> None:
    assert EARTH_RADIUS_EQUATOR_m * (1 - EARTH_FLATTENING) == pytest.approx(EARTH_RADIUS_POLE_m, abs=1e-4)

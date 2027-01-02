"""SGP4 as the package flies long ellipses, against the public Python package."""

import math

import numpy as np
import pytest
from sgp4.api import WGS72, Satrec
from walkersim._core import Sgp4Cpu, Sgp4MeanElements

from walkersim.propagation import utc_epoch
from walkersim.synthesis.regional_ellipses.flown import EPOCH

JULIAN_DATE_1950 = 2433281.5


@pytest.mark.parametrize(
    ("turns_per_day", "eccentricity", "inclination_deg"),
    [(2.00613, 0.74, 63.43), (1.5045, 0.55, 63.43), (1.0027, 0.27, 63.43), (1.0027, 0.0001, 45.0)],
)
def test_sgp4_flies_long_orbits_like_the_public_package(turns_per_day, eccentricity, inclination_deg) -> None:
    """Over a year. Both are Vallado's formulas; what is tested is how the elements are handed over."""
    epoch = utc_epoch(EPOCH)
    mean_motion_rad_s = turns_per_day * 2 * math.pi / 86400
    inclination, node, perigee, anomaly = np.radians([inclination_deg, 100.0, 270.0, 40.0]).tolist()
    element = Sgp4MeanElements(mean_motion_rad_s, eccentricity, inclination, node, perigee, anomaly)
    seconds = np.linspace(0, 365 * 86400.0, 2001)
    ours_m = Sgp4Cpu([element], epoch).positions_teme(seconds)[:, 0]

    public = Satrec()
    days = epoch.julian_day + epoch.day_fraction - JULIAN_DATE_1950
    shape = (eccentricity, perigee, inclination, anomaly, mean_motion_rad_s * 60, node)
    public.sgp4init(WGS72, "i", 1, days, 0.0, 0.0, 0.0, *shape)
    errors, theirs_km, _ = public.sgp4_array(
        np.full(seconds.shape, epoch.julian_day), epoch.day_fraction + seconds / 86400
    )
    assert not errors.any()
    assert np.abs(ours_m - 1e3 * theirs_km).max() < 1e-3

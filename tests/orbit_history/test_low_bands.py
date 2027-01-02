"""What low shells serve, and how near they are to a cycle, on satellites that never flew."""

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import DAILY_CYCLE, five_payloads, fly, on_one_track
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.daily import latest_elements
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.low_bands import carried_on, write_low_bands
from walkersim.orbit_history.payloads import Payload
from walkersim.propagation import walker_delta_orbits


def test_an_orbit_carried_on_by_J2_stays_with_one_that_is_flown():
    orbits = walker_delta_orbits(560e3, 35.0, num_planes=3, sats_per_plane=2, phasing=1)
    sets = fly(orbits, 10)
    first_day = float(np.floor(sets.day.min()) + 1)
    carried = carried_on(latest_elements(sets.select(sets.day <= first_day), first_day), 8)
    later = sets.select((sets.day > first_day + 6) & (sets.day <= first_day + 7))
    flown = latest_elements(later, first_day + 7)
    turned_apart_deg = (carried.node_deg[7] - flown.node_deg[0] + 180) % 360 - 180
    # SGP4 has the terms after J2, which at 35 degrees turn a plane by 0.02 degrees a day less
    assert np.abs(turned_apart_deg).max() < 0.2


def test_only_a_track_that_repeats_keeps_longitudes_unlike(tmp_path):
    def evenness(today: ElementSets) -> float:
        write_low_bands(today, five_payloads(), tmp_path)
        (row,) = read_rows(tmp_path / "low_bands.csv")
        return float(row["fewest_over_most_at_equator"])

    assert evenness(on_one_track()) < 0.95
    assert evenness(on_one_track(higher_m=20000.0)) > 0.97


def test_a_large_shell_is_put_beside_its_nearest_cycle(tmp_path):
    num_sats = 100
    radius_m = EARTH_RADIUS_EQUATOR_m + DAILY_CYCLE.orbit_height_m
    sets = fly([CircularOrbit(radius_m, np.radians(142), 1.0, 0.5 + 1e-3 * k) for k in range(num_sats)], 0)
    names = {k: Payload(f"MANY {k}", "NOBODY", "+", "2026-01-01") for k in range(num_sats)}
    write_low_bands(sets.select(np.append(np.diff(sets.satellite) != 0, True)), names, tmp_path)
    (row,) = read_rows(tmp_path / "large_shells.csv")
    assert (row["turns"], row["days"], row["num_sats"]) == ("14", "1", "100")
    # The row is 0.099 rad long, or 5.7 degrees. Along the orbit that moves the track by a fourteenth of it,
    # and the distance between passes is a fourteenth of a turn
    assert float(row["tracks_within_share"]) == pytest.approx(np.degrees(0.099) / 360, abs=0.01)

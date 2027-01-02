"""Low groups on one ground track, and the bands and systems of today, on satellites that never flew."""

import numpy as np
import pytest
from walkersim._core import CircularOrbit

from tests.orbit_history.made_up_shells import fly
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.orbit_history.common_tracks import common_tracks, write_common_tracks
from walkersim.orbit_history.csv_table import read_rows
from walkersim.orbit_history.element_sets import ElementSets
from walkersim.orbit_history.low_bands import write_low_bands
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.repeating_tracks import RepeatingOrbit
from walkersim.orbit_history.systems import System, members_today

CYCLE = RepeatingOrbit(14, 1, 142.0)
BEHIND_days = np.array([0.0, 0.3, 0.55, 0.6, 0.8])


def on_one_track(beside_deg: float = 0.0, higher_m: float = 0.0) -> ElementSets:
    """Five satellites in five planes, each `BEHIND_days` after the first on its track, or each further east
    than the one before. One set each."""
    nodes_rad = 1.0 + 2 * np.pi * BEHIND_days + np.radians(beside_deg) * np.arange(5)
    places_rad = 0.5 - 2 * np.pi * 14 * BEHIND_days
    radius_m = EARTH_RADIUS_EQUATOR_m + CYCLE.orbit_height_m + higher_m
    sets = fly(
        [CircularOrbit(radius_m, np.radians(142), *each) for each in zip(nodes_rad, places_rad, strict=True)],
        0,
    )
    return sets.select(np.append(np.diff(sets.satellite) != 0, True))


def payloads(name: str = "GROUP") -> dict[int, Payload]:
    return {k: Payload(f"{name}-{k}", "NOBODY", "+", "2026-01-01") for k in range(5)}


def test_five_planes_on_one_track_are_found_and_their_order_on_it(tmp_path):
    (track,) = common_tracks(on_one_track(), payloads())
    assert (track.turns, track.days, len(track.members), track.num_planes) == (14, 1, 5, 5)
    assert np.ptp(track.crossing_deg) < 0.1
    write_common_tracks(on_one_track(), payloads(), tmp_path)
    behind = np.array([float(row["days_behind_first"]) for row in read_rows(tmp_path / "common_tracks.csv")])
    np.testing.assert_allclose(behind % 1, BEHIND_days, atol=0.002)


@pytest.mark.parametrize("change", [{"beside_deg": 5.0}, {"higher_m": 2000.0}])
def test_satellites_beside_each_other_or_on_a_track_that_moves_are_not(change):
    assert common_tracks(on_one_track(**change), payloads()) == []


def test_only_a_track_that_repeats_keeps_longitudes_unlike(tmp_path):
    def evenness(today: ElementSets) -> float:
        write_low_bands(today, payloads(), tmp_path)
        (row,) = read_rows(tmp_path / "low_bands.csv")
        return float(row["fewest_over_most_at_equator"])

    assert evenness(on_one_track()) < 0.95
    assert evenness(on_one_track(higher_m=20000.0)) > 0.97


def test_a_large_shell_is_put_beside_its_nearest_cycle(tmp_path):
    num_sats = 100
    radius_m = EARTH_RADIUS_EQUATOR_m + CYCLE.orbit_height_m
    sets = fly([CircularOrbit(radius_m, np.radians(142), 1.0, 0.5 + 1e-3 * k) for k in range(num_sats)], 0)
    names = {k: Payload(f"MANY {k}", "NOBODY", "+", "2026-01-01") for k in range(num_sats)}
    write_low_bands(sets.select(np.append(np.diff(sets.satellite) != 0, True)), names, tmp_path)
    (row,) = read_rows(tmp_path / "large_shells.csv")
    assert (row["turns"], row["days"], row["num_sats"]) == ("14", "1", "100")
    # 0.1 degrees between neighbours along the orbit move the track by a fourteenth of it
    assert float(row["tracks_within_share"]) == pytest.approx(np.degrees(0.099) / 360, abs=0.01)


def test_a_system_has_the_working_satellites_of_its_owner_name_and_cycle():
    today = on_one_track()
    system = System("Group", ("NOBODY",), ("GROUP",), ((14, 1),))
    names = payloads()
    assert len(members_today(system, today, names)) == 5
    names[1] = Payload("GROUP-1", "NOBODY", "-", "2026-01-01")
    names[2] = Payload("OTHER-2", "NOBODY", "+", "2026-01-01")
    names[3] = Payload("GROUP-3", "SOMEBODY", "+", "2026-01-01")
    assert members_today(system, today, names).satellite.tolist() == [0, 4]
    assert len(members_today(System("Other", ("NOBODY",), ("GROUP",), ((15, 1),)), today, names)) == 0

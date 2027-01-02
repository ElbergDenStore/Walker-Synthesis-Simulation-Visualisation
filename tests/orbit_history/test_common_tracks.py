"""Low groups on one ground track, on satellites that never flew."""

import numpy as np
import pytest

from tests.orbit_history.made_up_shells import BEHIND_days, five_payloads, on_one_track
from walkersim.orbit_history.common_tracks import common_tracks, write_common_tracks
from walkersim.orbit_history.csv_table import read_rows


def test_five_planes_on_one_track_are_found_and_their_order_on_it(tmp_path):
    (track,) = common_tracks(on_one_track(), five_payloads())
    assert (track.turns, track.days, len(track.members), track.num_planes) == (14, 1, 5, 5)
    assert np.ptp(track.crossing_deg) < 0.1
    write_common_tracks(on_one_track(), five_payloads(), tmp_path)
    behind = np.array([float(row["days_behind_first"]) for row in read_rows(tmp_path / "common_tracks.csv")])
    np.testing.assert_allclose(behind % 1, BEHIND_days, atol=0.002)


@pytest.mark.parametrize("change", [{"beside_deg": 5.0}, {"higher_m": 2000.0}])
def test_satellites_beside_each_other_or_on_a_track_that_moves_are_not(change):
    assert common_tracks(on_one_track(**change), five_payloads()) == []

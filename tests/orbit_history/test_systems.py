"""Which satellites of today belong to a system, on satellites that never flew."""

from tests.orbit_history.made_up_shells import five_payloads, on_one_track
from walkersim.orbit_history.payloads import Payload
from walkersim.orbit_history.systems import System, members_today


def test_a_system_has_the_working_satellites_of_its_owner_name_and_cycle():
    today = on_one_track()
    system = System("Group", ("NOBODY",), ("GROUP",), ((14, 1),))
    names = five_payloads()
    assert len(members_today(system, today, names)) == 5
    names[1] = Payload("GROUP-1", "NOBODY", "-", "2026-01-01")
    names[2] = Payload("OTHER-2", "NOBODY", "+", "2026-01-01")
    names[3] = Payload("GROUP-3", "SOMEBODY", "+", "2026-01-01")
    assert members_today(system, today, names).satellite.tolist() == [0, 4]
    assert len(members_today(System("Other", ("NOBODY",), ("GROUP",), ((15, 1),)), today, names)) == 0

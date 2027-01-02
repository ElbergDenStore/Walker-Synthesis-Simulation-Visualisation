"""Writes the tables in `data/real_regional/`, in the order in which `docs/real_regional_constellations.md`
uses them: which satellites keep a track, who follows whom, whose planes are in step, the long ellipses, and
what the systems serve.
"""

from pathlib import Path

from walkersim.orbit_history.common_tracks import write_common_tracks
from walkersim.orbit_history.element_sets import read_celestrak_csv
from walkersim.orbit_history.ellipses import write_ellipses
from walkersim.orbit_history.held_tables import write_held
from walkersim.orbit_history.held_tracks import track_satellites
from walkersim.orbit_history.low_bands import write_low_bands
from walkersim.orbit_history.low_shells import write_low_shells
from walkersim.orbit_history.payloads import read_payload_series, read_payloads
from walkersim.orbit_history.same_track import write_same_track
from walkersim.orbit_history.service_tables import write_service
from walkersim.orbit_history.walker_beside import write_beside_walker
from walkersim.orbit_history.with_the_sun import write_with_the_sun

CATALOGUE_FILE = "satcat.csv"
ACTIVE_FILE = "active.csv"


def write_regional(folder: Path, output: Path) -> list[Path]:
    """Read the catalogue, the orbits of today and the year of element sets, and write all tables."""
    payloads = read_payloads(folder / CATALOGUE_FILE)
    today = read_celestrak_csv(folder / ACTIVE_FILE).in_order()
    year = read_payload_series(folder / "series", payloads)
    satellites = track_satellites(year, payloads)
    return [
        *write_held(satellites, output),
        *write_same_track(satellites, today, payloads, output),
        *write_with_the_sun(satellites, output),
        *write_low_shells(satellites, today, payloads, output),
        *write_low_bands(today, payloads, output),
        *write_common_tracks(today, payloads, output),
        *write_ellipses(satellites, year, today, payloads, output),
        *write_service(today, payloads, output),
        *write_beside_walker(today, payloads, output),
    ]

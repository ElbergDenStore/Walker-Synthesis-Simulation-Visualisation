"""`repeating_tracks.csv` and `one_region.csv`: what a place or a region could gain from ground tracks that
repeat.

Calculated, not measured. `repeating_tracks.py` says what the shares of time mean and what follows from them.
"""

from pathlib import Path

import numpy as np

from walkersim.orbit_history.csv_table import Row, write_rows
from walkersim.orbit_history.repeating_tracks import (
    RepeatingTrack,
    longest_mean_over_width,
    longitudes_between_tracks_deg,
    time_in_view,
)

TRACKS = ((15, 1), (14, 1), (13, 1), (12, 1), (29, 2), (27, 2), (43, 3), (41, 3))
"""Turns and days after which a track closes. From 400 to 2000 km these are all that close after one day;
those of two and three days lie in between, around the one of 14 turns a day."""
LATITUDES_deg = np.arange(0, 86, 5.0)
MIN_ELEVATIONS_deg = (10.0, 20.0, 30.0)
"""Those that the website offers."""
INCLINATIONS_deg = np.arange(0, 91, 1.0)
"""Of these the best is taken, for the place and for the band each. Retrograde orbits are left out."""

REGIONS = {
    "a place at 55° north": ((55.0, 55.0), 0.0),
    "Denmark": ((54.6, 57.8), 7.1),
    "Greenland": ((59.8, 83.6), 62.0),
}
"""Latitudes, and width in longitude, both in degrees. Denmark is without Bornholm."""
REGION_MIN_ELEVATION_deg = 20.0
ALLOWANCE = 0.01
"""Share by which the steps in time, longitude and inclination may make a time in view too short."""
BAND_COUNTS = {
    "a place at 55° north": {15: 72, 14: 42, 13: 29, 12: 22},
    "Denmark": {15: 78, 14: 44, 13: 30, 12: 22},
    "Greenland": {15: 131, 14: 58, 13: 33, 12: 22},
}
"""The fewest satellites of a Walker constellation that always covers the latitudes of the region all around
the Earth, by turns per day, at the height in the table. For the one place, 54.9 to 55.1 degrees. Proven by
`walkersim synthesize numerical`, which is a higher layer than this one, so its answers are written down here
and tests/orbit_history/test_repeating_tracks.py asks it again."""


def write_regions(output: Path) -> list[Path]:
    """Write both tables into a folder."""
    return [
        write_rows(
            output / "repeating_tracks.csv",
            [
                row
                for track in TRACKS
                for elevation in MIN_ELEVATIONS_deg
                for row in _track_rows(track, elevation)
            ],
            "Calculated: how long one satellite is in view of a place at the best longitude under a "
            "repeating track, against one under a track that does not repeat. Each at its best inclination.",
        ),
        write_rows(
            output / "one_region.csv",
            [row for turns, days in TRACKS if days == 1 for row in region_rows(turns)],
            "Calculated: the number of satellites that no constellation for one region can go below, and the "
            "fewest that cover its latitudes all around the Earth.",
        ),
    ]


def shares_by_inclination(
    track: tuple[int, int], latitudes_deg: np.ndarray, min_elevation_deg: float
) -> np.ndarray:
    """Return the share of the time in view, `[inclination, latitude, longitude]`."""
    shares = []
    for inclination_deg in INCLINATIONS_deg:
        repeating = RepeatingTrack(*track, inclination_deg)
        longitudes = longitudes_between_tracks_deg(repeating)
        shares.append(time_in_view(repeating, latitudes_deg, longitudes, min_elevation_deg))
    return np.array(shares)


def _track_rows(track: tuple[int, int], min_elevation_deg: float) -> list[Row]:
    """Return a row per latitude for one track."""
    shares = shares_by_inclination(track, LATITUDES_deg, min_elevation_deg)
    of_band = shares.mean(axis=-1)
    of_place = shares.max(axis=-1)
    rows = []
    for index, latitude in enumerate(LATITUDES_deg):
        best_for_band, best_for_place = of_band[:, index].argmax(), of_place[:, index].argmax()
        band, place = of_band[best_for_band, index], of_place[best_for_place, index]
        half_width, quarter_width = (
            longest_mean_over_width(shares[:, index], width).max() for width in (1 / 2, 1 / 4)
        )
        inclination_deg = float(INCLINATIONS_deg[best_for_place])
        rows.append(
            {
                "turns": track[0],
                "days": track[1],
                "min_elevation_deg": min_elevation_deg,
                "latitude_deg": latitude,
                "orbit_height_km": round(RepeatingTrack(*track, inclination_deg).orbit_height_m / 1000, 1),
                "inclination_for_band_deg": INCLINATIONS_deg[best_for_band],
                "time_in_view_band_pct": round(100 * band, 3),
                "inclination_for_place_deg": inclination_deg,
                "time_in_view_place_pct": round(100 * place, 3),
                "gain_of_place": round(place / band, 3),
                "gain_same_inclination": round(place / of_band[best_for_place, index], 3),
                "gain_quarter_of_track_distance": round(quarter_width / band, 3),
                "gain_half_of_track_distance": round(half_width / band, 3),
            }
        )
    return rows


def region_rows(turns: int) -> list[Row]:
    """Return a row per region for satellites that go around so often per day.

    Each latitude of a region alone asks for a number of satellites, and the one that asks for most decides.
    """
    rows = []
    for name, ((south_deg, north_deg), width_deg) in REGIONS.items():
        latitudes = np.linspace(south_deg, north_deg, 1 if south_deg == north_deg else 7)
        shares = shares_by_inclination((turns, 1), latitudes, REGION_MIN_ELEVATION_deg)
        of_region = longest_mean_over_width(shares, min(1, width_deg * turns / 360)).max(axis=0)
        best_for_band = shares.mean(axis=-1).min(axis=1).argmax()
        height_m = RepeatingTrack(turns, 1, float(INCLINATIONS_deg[best_for_band])).orbit_height_m
        at_least, band = int(np.ceil((1 - ALLOWANCE) / of_region.min())), BAND_COUNTS[name][turns]
        rows.append(
            {
                "region": name,
                "south_deg": south_deg,
                "north_deg": north_deg,
                "width_deg": width_deg,
                "min_elevation_deg": REGION_MIN_ELEVATION_deg,
                "turns_per_day": turns,
                "orbit_height_km": round(height_m / 1000),
                "satellites_for_band": band,
                "satellites_at_least_for_region": at_least,
                "saves_at_most_pct": round(100 * (1 - at_least / band), 1),
            }
        )
    return rows

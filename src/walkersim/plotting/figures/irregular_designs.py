"""Figures of `docs/regional_beyond_walker.md`: what an irregular design for a region looks like.

    walkersim figure irregular-place
    walkersim figure irregular-denmark

Left: the ground tracks of all satellites near the region over one repetition, in the longitudes and latitudes
of a plain map. Right: how many satellites stand high enough over the worst place of the region in the first
hours of a day, and for which share of the whole day. Drawn from the tables in `data/beyond_walker/`.
"""

import math
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from walkersim._core import CircularOrbit, KeplerCpu, UniformRotation
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.exact_coverage.exact_check import mean_motion_rad_s
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geodesy import geodetic_to_ecef
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, ORANGE, apply_style, axis_label, figure_title
from walkersim.synthesis.regional.cases import region_named

TABLES = REPOSITORY / "data/beyond_walker"
SHOWN = {
    "place": ("One place at 35° north", 20.0, "12/1", "east"),
    "denmark": ("Denmark", 20.0, "15/1", "east"),
}
"""Region, minimum elevation, track and direction of the rows that are drawn."""
AROUND_deg = (45.0, 25.0)
"""How much is shown around the region, in longitude and in latitude."""
STEPS_PER_TURN = 720
HOURS_SHOWN = 4
"""Of the day. With dozens of hand-overs a day, all 24 would be one block of colour."""


def stored_orbits(region: str, min_elevation_deg: float, track: str, flies: str) -> list[CircularOrbit]:
    """Return the satellites of a design in `irregular_satellites.csv`."""
    return [
        CircularOrbit(
            float(row["orbit_radius_m"]),
            *(math.radians(float(row[name])) for name in ("inclination_deg", "node_deg", "along_orbit_deg")),
        )
        for row in read_rows(TABLES / "irregular_satellites.csv")
        if (row["region"], float(row["min_elevation_deg"]), row["track"], row["flies"])
        == (region, min_elevation_deg, track, flies)
    ]


def draw(name: str) -> Figure:
    """Draw one design."""
    region_name, min_elevation_deg, track_name, flies = SHOWN[name]
    orbits = stored_orbits(region_name, min_elevation_deg, track_name, flies)
    region, track = (
        region_named(region_name, min_elevation_deg),
        RepeatingTrack(*map(int, track_name.split("/"))),
    )
    apply_style()
    figure, (on_map, in_view) = plt.subplots(1, 2)
    _draw_tracks(on_map, orbits, track, region)
    _draw_in_view(in_view, orbits, track, region)
    height_km = (orbits[0].radius_m - EARTH_RADIUS_EQUATOR_m) / 1e3
    parameters = {
        "satellites": str(len(orbits)),
        "orbit height": f"{height_km:.0f} km",
        "inclination": f"{math.degrees(orbits[0].inclination_rad):.1f}°",
        "min. elevation": f"{min_elevation_deg:g}°",
    }
    figure.suptitle(
        figure_title(f"an irregular constellation for {region_name}", parameters),
        fontsize=12,
        fontweight="bold",
    )
    return figure


def _draw_tracks(axes: Axes, orbits: list[CircularOrbit], track: RepeatingTrack, region: Region) -> None:
    """Draw where the satellites pass near the region, and where they are at the first moment."""
    (south, north), (west, east) = region.latitude_range_deg, region.longitude_range_deg
    middle_deg = (west + east) / 2
    phase = np.linspace(0, 2 * np.pi * track.turns, STEPS_PER_TURN * track.turns)
    for orbit in orbits:
        longitude, latitude = _places_below(orbit, phase, track, middle_deg)
        longitude[np.abs(np.diff(longitude, append=longitude[-1])) > 180] = np.nan  # not across the map
        axes.plot(longitude, latitude, color=BLUE, linewidth=0.5)
        longitude, latitude = _places_below(orbit, np.zeros(1), track, middle_deg)
        axes.plot(longitude, latitude, "o", color=ORANGE, markersize=5, zorder=3)
    if region.width_deg == 0:
        axes.plot(west, south, "*", color="black", markersize=12)
    else:
        axes.add_patch(
            Rectangle((west, south), east - west, north - south, fill=False, linewidth=2, edgecolor="black")
        )
    axes.set(
        xlim=(west - AROUND_deg[0], east + AROUND_deg[0]),
        ylim=(max(-90, south - AROUND_deg[1]), min(90, north + AROUND_deg[1])),
        xlabel=axis_label("longitude", "deg"),
        ylabel=axis_label("latitude", "deg"),
    )
    axes.set_title("Ground Tracks\nof One Day", fontsize=10)


def _places_below(
    orbit: CircularOrbit, phase: np.ndarray, track: RepeatingTrack, middle_deg: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return longitudes, counted within 180 degrees of a middle one, and geocentric latitudes in degrees."""
    along = orbit.argument_of_latitude_rad + phase
    from_node = np.arctan2(math.cos(orbit.inclination_rad) * np.sin(along), np.cos(along))
    longitude_deg = np.degrees(orbit.ascending_node_rad + from_node - track.days_per_turn * phase)
    longitude_deg = (longitude_deg - middle_deg + 180) % 360 - 180 + middle_deg
    return longitude_deg, np.degrees(np.arcsin(math.sin(orbit.inclination_rad) * np.sin(along)))


def _draw_in_view(axes: Axes, orbits: list[CircularOrbit], track: RepeatingTrack, region: Region) -> None:
    """Draw how many satellites stand high enough over the worst place."""
    worst = worst_point_of_region(orbits, track, region, tolerance_deg=0.01)
    latitude, longitude = worst.latitude, worst.longitude
    place_m = geodetic_to_ecef(math.degrees(latitude), math.degrees(longitude))
    up = [
        math.cos(latitude) * math.cos(longitude),
        math.cos(latitude) * math.sin(longitude),
        math.sin(latitude),
    ]
    mean_motion = mean_motion_rad_s(orbits[0].radius_m)
    day = np.linspace(0, 1, STEPS_PER_TURN * track.turns)
    propagator = KeplerCpu(orbits, UniformRotation(0.0, track.days_per_turn * mean_motion))
    sight_m = propagator.positions_ecef(day * 2 * np.pi * track.turns / mean_motion) - place_m
    sine = (sight_m * up).sum(axis=-1) / np.linalg.norm(sight_m, axis=-1)
    num_in_view = (sine >= math.sin(math.radians(region.min_elevation_deg))).sum(axis=1)
    axes.step(24 * day, num_in_view, where="post", color=BLUE, linewidth=0.8)
    shares = [float((num_in_view == count).mean()) for count in (1, 2)]
    axes.set(
        xlim=(0, HOURS_SHOWN),
        ylim=(0, num_in_view.max() + 1),
        xlabel=axis_label("time", "h"),
        ylabel=axis_label("satellites in view", None),
    )
    axes.set_xticks(range(HOURS_SHOWN + 1))
    axes.set_yticks(range(num_in_view.max() + 2))
    axes.set_title(
        f"Worst Place ({math.degrees(latitude):.1f}° N, {math.degrees(longitude):.1f}° E):\n"
        f"One {shares[0]:.0%}, Two {shares[1]:.0%} of the Day",
        fontsize=10,
    )


def make_place(output_dir: Path) -> list[Path]:
    """Write `irregular_place.png`."""
    return _make("place", output_dir)


def make_denmark(output_dir: Path) -> list[Path]:
    """Write `irregular_denmark.png`."""
    return _make("denmark", output_dir)


def _make(name: str, output_dir: Path) -> list[Path]:
    figure = draw(name)
    path = save_figure(
        figure,
        output_dir / f"irregular_{name}.png",
        command=figure_command(f"irregular-{name}"),
        config={
            "table": (TABLES / "irregular_satellites.csv").relative_to(REPOSITORY).as_posix(),
            "row": SHOWN[name],
        },
        notes="From stored results: walkersim synthesize beyond-walker. "
        "docs/regional_beyond_walker.md explains them.",
    )
    plt.close(figure)
    return [path]

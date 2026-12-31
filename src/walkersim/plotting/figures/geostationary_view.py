"""Still picture: a geostationary satellite, to scale, and how low it stands for people in the north.

    walkersim figure geostationary --output src/walkersim/web/static/loops

It turns with the Earth, so in this picture, which turns along, nothing moves. The angles are those of
`geostationary_elevation_deg`, the highest that the satellite can stand at each latitude.
"""

import math
from pathlib import Path

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import geostationary_elevation_deg, synchronous_semi_major_axis_m
from walkersim.plotting.figures.loop_parts import (
    BLUE,
    ORANGE,
    SEA,
    SOFT,
    WHITE,
    YELLOW,
    svg_document,
    text,
    write_svg_files,
)
from walkersim.plotting.figures.output import figure_command

PLACES = (("Denmark", 56.0, BLUE), ("Tromsø", 69.6, YELLOW), ("Svalbard", 78.2, ORANGE))
"""Name, latitude in degrees, and colour."""

HEIGHT_km = (synchronous_semi_major_axis_m() - EARTH_RADIUS_EQUATOR_m) / 1000

EARTH_RADIUS = 50.0
EARTH_X, EQUATOR_Y = 54.0, 226.0
FIRST_LABEL_Y, LINE_HEIGHT = 60, 24


def draw() -> str:
    """Return the drawing as SVG."""
    satellite_x = EARTH_X + EARTH_RADIUS * synchronous_semi_major_axis_m() / EARTH_RADIUS_EQUATOR_m
    parts = [
        text(200, 26, "How high a geostationary satellite stands"),
        f'<path d="M{EARTH_X:g} {EQUATOR_Y:g}H{satellite_x:.1f}" stroke="{SOFT}" stroke-dasharray="4 4"/>',
        f'<circle cx="{EARTH_X:g}" cy="{EQUATOR_Y:g}" r="{EARTH_RADIUS:g}" fill="{SEA}"/>',
        text(EARTH_X, EQUATOR_Y + 5, "Earth"),
        text(225, EQUATOR_Y + 22, f"{HEIGHT_km:,.0f} km above the equator".replace(",", " "), SOFT),
    ]
    # From the north down, so that the names stand in the order of the places on the globe.
    for row, (name, latitude_deg, color) in enumerate(reversed(PLACES)):
        latitude = math.radians(latitude_deg)
        x = EARTH_X + EARTH_RADIUS * math.cos(latitude)
        y = EQUATOR_Y - EARTH_RADIUS * math.sin(latitude)
        elevation = f"{float(geostationary_elevation_deg(latitude_deg)):.0f}°"
        parts += [
            f'<path d="M{x:.1f} {y:.1f}L{satellite_x:.1f} {EQUATOR_Y:g}" stroke="{color}"/>',
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>',
            text(
                130,
                FIRST_LABEL_Y + row * LINE_HEIGHT,
                f"{name}: {elevation} above the horizon",
                color,
                text_anchor="start",
            ),
        ]
    parts.append(f'<circle cx="{satellite_x:.1f}" cy="{EQUATOR_Y:g}" r="6" fill="{WHITE}"/>')
    return svg_document("A geostationary satellite, seen from the side", parts)


def numbers() -> dict[str, float]:
    """Return what the picture shows."""
    elevations = {
        f"elevation_{name}_deg": float(geostationary_elevation_deg(latitude_deg))
        for name, latitude_deg, _ in PLACES
    }
    return {"orbit_height_km": HEIGHT_km, **elevations}


def make(output_dir: Path) -> list[Path]:
    """Write `geostationary.svg` and the numbers."""
    return write_svg_files(
        output_dir, "geostationary", {"": draw()}, command=figure_command("geostationary"), numbers=numbers()
    )

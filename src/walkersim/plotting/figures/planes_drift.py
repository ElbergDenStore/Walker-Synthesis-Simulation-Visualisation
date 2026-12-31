"""Moving picture: orbital planes seen from above the North Pole, which turn together only if they are alike.

    walkersim figure planes-drift --output src/walkersim/web/static/loops

The flattened Earth turns every orbital plane about its axis, westward for the orbits shown here. How fast
depends on height and inclination. On the left, two planes with the same height and inclination keep the angle
between them; on the right, two that differ start together and drift apart. The orbits are those of Starlink's
first shell and of OneWeb. The rates come from `node_drift_deg_per_day`.

Each plane is drawn as its orbit, with a hand like that of a clock from the pole to the place where the
satellites cross the equator northward. The part of an orbit south of the equator is fainter, and hidden by
the Earth.
"""

from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import node_drift_deg_per_day
from walkersim.plotting.figures.loop_parts import (
    BLUE,
    ORANGE,
    SEA,
    SOFT,
    WHITE,
    WIDTH,
    YELLOW,
    Clock,
    svg_document,
    text,
    write_svg_files,
)
from walkersim.plotting.figures.output import figure_command

LOW_ORBIT = (550.0, 53.0)
HIGH_ORBIT = (1200.0, 87.9)
"""Orbit height in km and inclination in degrees."""

NUM_DAYS = 40
DAYS_PER_LABEL = 5
DURATION_S = 10.0
MOVES_UNTIL = 0.8
"""The planes turn for this share of the loop. Then the last day stands, to be read."""
STILL_AT = 0.9

FIRST_NODE_DEG = 90.0  # up in the picture
SECOND_PLANE_DEG = 60.0
"""How far ahead the second plane on the left is."""

EARTH_RADIUS = 66.0
LEFT_CENTER, RIGHT_CENTER = (WIDTH / 4, 158.0), (3 * WIDTH / 4, 158.0)


def drift_deg_per_day(orbit: tuple[float, float]) -> float:
    """Return how fast the plane of a circular orbit turns; positive is eastward, counterclockwise here."""
    height_km, inclination_deg = orbit
    return float(node_drift_deg_per_day(EARTH_RADIUS_EQUATOR_m + height_km * 1000, 0, inclination_deg))


def angle_between_deg(day: float) -> float:
    """Return how far the two planes on the right have drifted apart."""
    return abs(drift_deg_per_day(LOW_ORBIT) - drift_deg_per_day(HIGH_ORBIT)) * day


def draw(is_moving: bool) -> str:
    """Return the drawing as SVG, moving or as the still picture."""
    clock = Clock(DURATION_S, STILL_AT, is_moving)
    days = range(0, NUM_DAYS + 1, DAYS_PER_LABEL)
    alike = [(LOW_ORBIT, FIRST_NODE_DEG, BLUE), (LOW_ORBIT, FIRST_NODE_DEG + SECOND_PLANE_DEG, YELLOW)]
    different = [(LOW_ORBIT, FIRST_NODE_DEG, BLUE), (HIGH_ORBIT, FIRST_NODE_DEG, ORANGE)]
    return svg_document(
        "Orbital planes seen from above the North Pole",
        [
            text(LEFT_CENTER[0], 24, "Same height and inclination"),
            text(LEFT_CENTER[0], 44, _orbit_name(LOW_ORBIT), BLUE),
            _planes(clock, LEFT_CENTER, alike),
            text(LEFT_CENTER[0], 262, f"always {SECOND_PLANE_DEG:.0f}° apart"),
            text(RIGHT_CENTER[0], 24, "Height and inclination differ"),
            text(RIGHT_CENTER[0] - 50, 44, _orbit_name(LOW_ORBIT), BLUE),
            text(RIGHT_CENTER[0] + 42, 44, _orbit_name(HIGH_ORBIT), ORANGE),
            _planes(clock, RIGHT_CENTER, different),
            clock.changing_text(
                RIGHT_CENTER[0],
                262,
                [f"{angle_between_deg(day):.0f}° apart" for day in days],
                WHITE,
                MOVES_UNTIL,
            ),
            text(12, 288, "Seen from above the North Pole", SOFT, text_anchor="start"),
            clock.changing_text(RIGHT_CENTER[0], 288, [f"Day {day}" for day in days], WHITE, MOVES_UNTIL),
        ],
    )


def _orbit_name(orbit: tuple[float, float]) -> str:
    return f"{orbit[0]:g} km, {orbit[1]:g}°"


def _planes(
    clock: Clock, center: tuple[float, float], planes: list[tuple[tuple[float, float], float, str]]
) -> str:
    """Return the Earth between the southern and northern halves of orbits (orbit, first node, colour)."""
    southern, northern = [], []
    for orbit, node_deg, color in planes:
        turn_deg = drift_deg_per_day(orbit) * NUM_DAYS
        halves = _orbit_halves(orbit, node_deg, color)
        for half, layer in zip(halves, (southern, northern), strict=True):
            layer.append(clock.turning(half, center, turn_deg, MOVES_UNTIL))
    x, y = center
    earth = (
        f'<circle cx="{x:g}" cy="{y:g}" r="{EARTH_RADIUS:g}" fill="{SEA}"/>'
        f'<g stroke="{SOFT}" stroke-opacity="0.35" stroke-width="0.7">'
        + "".join(
            f'<circle cx="{x:g}" cy="{y:g}" r="{EARTH_RADIUS * np.cos(np.radians(latitude)):.1f}"/>'
            for latitude in (30, 60)
        )
        + "</g>"
    )
    return clock.fading("".join(southern)) + earth + clock.fading("".join(northern))


def _orbit_halves(orbit: tuple[float, float], node_deg: float, color: str) -> tuple[str, str]:
    """Return the southern half of an orbit, and the northern half with the hand to its node."""
    height_km, inclination_deg = orbit
    radius = EARTH_RADIUS * (1 + height_km * 1000 / EARTH_RADIUS_EQUATOR_m)
    along = np.linspace(0, np.pi, 33)
    node = np.radians(node_deg)

    def path(angles: np.ndarray) -> str:
        from_node, across = (
            radius * np.cos(angles),
            radius * np.sin(angles) * np.cos(np.radians(inclination_deg)),
        )
        x = from_node * np.cos(node) - across * np.sin(node)
        y = from_node * np.sin(node) + across * np.cos(node)
        return "M" + "L".join(f"{a:.1f} {-b:.1f}" for a, b in zip(x, y, strict=True))

    hand_x, hand_y = radius * np.cos(node), -radius * np.sin(node)
    southern = f'<path d="{path(along + np.pi)}" stroke="{color}" stroke-width="1.5" stroke-opacity="0.45"/>'
    northern = (
        f'<path d="{path(along)}" stroke="{color}" stroke-width="2"/>'
        f'<path d="M0 0L{hand_x:.1f} {hand_y:.1f}" stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
        f'<circle cx="{hand_x:.1f}" cy="{hand_y:.1f}" r="5" fill="{color}"/>'
    )
    return southern, northern


def numbers() -> dict[str, float]:
    """Return what the loop shows."""
    return {
        "drift_550km_53deg_deg_per_day": drift_deg_per_day(LOW_ORBIT),
        "drift_1200km_87.9deg_deg_per_day": drift_deg_per_day(HIGH_ORBIT),
        "angle_after_40_days_deg": angle_between_deg(NUM_DAYS),
        "days_per_second": NUM_DAYS / (DURATION_S * MOVES_UNTIL),
        "duration_s": DURATION_S,
    }


def make(output_dir: Path) -> list[Path]:
    """Write `planes-drift.svg`, the still picture `planes-drift-still.svg`, and the numbers."""
    return write_svg_files(
        output_dir,
        "planes-drift",
        {"": draw(is_moving=True), "-still": draw(is_moving=False)},
        command=figure_command("planes-drift"),
        numbers=numbers(),
    )

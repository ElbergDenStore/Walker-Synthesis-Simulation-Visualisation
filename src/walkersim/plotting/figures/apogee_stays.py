"""Moving picture: the highest point of an elliptical orbit wanders, except at an inclination of 63.4 degrees.

    walkersim figure apogee-stays --output src/walkersim/web/static/loops

Both orbits are those of a Molniya satellite, which goes around twice while the Earth turns once, and differ
only in their inclination. Each is seen face on: the picture lies in the orbital plane, and turns with it
about the Earth's axis. The dashed line is where the plane cuts the plane of the equator, so everything above
it is north. The flattened Earth turns the ellipse within its plane (`apogee_drift_deg_per_day`). A dot stands
wherever the satellite is on the hour: they crowd at the apogee, where it is slow.

The Moon and the Sun disturb such high orbits too. Real satellites hold their apogee with a little fuel; the
picture shows what the Earth alone does.
"""

import math
from pathlib import Path

import numpy as np

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import (
    CRITICAL_INCLINATION_deg,
    apogee_drift_deg_per_day,
    synchronous_semi_major_axis_m,
)
from walkersim.plotting.figures.loop_parts import (
    BLUE,
    ORANGE,
    SEA,
    SOFT,
    WIDTH,
    Clock,
    svg_document,
    text,
    write_svg_files,
)
from walkersim.plotting.figures.output import figure_command

ECCENTRICITY = 0.74
OTHER_INCLINATION_deg = 45.0

DURATION_S = 12.0
"""In this time the ellipse at the other inclination turns around once, so the loop closes by itself."""
NUM_LABELS = 16
STILL_AT = 0.36
"""The apogee is then over the south, where it helps nobody in the north."""
DAYS_PER_MONTH = 365.25 / 12

HOURS_PER_ORBIT = 12
ORBIT_WIDTH = 92.0
"""From the middle of the Earth to the apogee, in the units of the drawing."""
LEFT_CENTER, RIGHT_CENTER = (WIDTH / 4, 144.0), (3 * WIDTH / 4, 144.0)


def apogee_drift(inclination_deg: float) -> float:
    """Return how fast the apogee of the Molniya orbit moves at an inclination, in degrees a day."""
    return float(apogee_drift_deg_per_day(synchronous_semi_major_axis_m(2), ECCENTRICITY, inclination_deg))


def days_shown() -> float:
    """Return how long the ellipse at the other inclination takes to turn around once."""
    return 360 / apogee_drift(OTHER_INCLINATION_deg)


def apogee_latitude_deg(inclination_deg: float, day: float) -> float:
    """Return the latitude below the apogee, which starts as far north as it can.

    sin(latitude) = sin(i) sin(u), where u is the angle along the orbit from the equator.
    """
    along_orbit = math.radians(90 + apogee_drift(inclination_deg) * day)
    return math.degrees(math.asin(math.sin(math.radians(inclination_deg)) * math.sin(along_orbit)))


def draw(is_moving: bool) -> str:
    """Return the drawing as SVG, moving or as the still picture."""
    clock = Clock(DURATION_S, STILL_AT, is_moving)
    days = [days_shown() * step / NUM_LABELS for step in range(NUM_LABELS)]
    parts = []
    for center, inclination_deg, color in (
        (LEFT_CENTER, OTHER_INCLINATION_deg, ORANGE),
        (RIGHT_CENTER, CRITICAL_INCLINATION_deg, BLUE),
    ):
        latitudes = [_latitude_in_words(apogee_latitude_deg(inclination_deg, day)) for day in days]
        labels = [f"Apogee over {latitude}" for latitude in latitudes]
        parts += [
            text(center[0], 26, f"Inclination {inclination_deg:.3g}°"),
            _equator(center, is_left=center is LEFT_CENTER),
            clock.turning(_ellipse(color), center, apogee_drift(inclination_deg) * days_shown()),
            text(center[0], 260, labels[0], color)
            if len(set(labels)) == 1
            else clock.changing_text(center[0], 260, labels, color),
        ]
    months = [f"Month {day / DAYS_PER_MONTH:.0f}" for day in days]
    return svg_document(
        "Two elliptical orbits, each seen face on", [*parts, clock.changing_text(WIDTH / 2, 288, months)]
    )


def _latitude_in_words(latitude_deg: float) -> str:
    """Return a latitude such as "45° N"."""
    degrees = round(abs(latitude_deg))
    return f"{degrees}° {'N' if latitude_deg > 0 else 'S'}" if degrees else "the equator"


def _equator(center: tuple[float, float], is_left: bool) -> str:
    """Return the line of the equator, with the names of its sides at the outer edge of the picture."""
    x, y = center
    edge, anchor = (x - 96, "start") if is_left else (x + 96, "end")
    return (
        f'<path d="M{x - 96:g} {y:g}H{x + 96:g}" stroke="{SOFT}" stroke-dasharray="4 4"/>'
        + text(edge, y - 42, "north", SOFT, text_anchor=anchor)
        + text(edge, y + 52, "south", SOFT, text_anchor=anchor)
    )


def _ellipse(color: str) -> str:
    """Return the Earth and the orbit with its apogee up, about the middle of the Earth."""
    semi_major = ORBIT_WIDTH / (1 + ECCENTRICITY)
    semi_minor = semi_major * math.sqrt(1 - ECCENTRICITY**2)
    earth_radius = semi_major * EARTH_RADIUS_EQUATOR_m / synchronous_semi_major_axis_m(2)
    from_perigee = eccentric_anomaly_rad(2 * np.pi * np.arange(HOURS_PER_ORBIT) / HOURS_PER_ORBIT)
    # The perigee is down. Seen from the north, satellites fly counterclockwise.
    hours_x = semi_minor * np.sin(from_perigee)
    hours_y = semi_major * (np.cos(from_perigee) - ECCENTRICITY)
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2"/>' for x, y in zip(hours_x, hours_y, strict=True)
    )
    return (
        f'<circle r="{earth_radius:.1f}" fill="{SEA}" stroke="{SOFT}" stroke-width="0.7"/>'
        f'<ellipse cy="{-semi_major * ECCENTRICITY:.1f}" rx="{semi_minor:.1f}" ry="{semi_major:.1f}" '
        f'stroke="{color}" stroke-width="1.5"/>'
        f'<path d="M0 {-earth_radius:.1f}V{-ORBIT_WIDTH:g}" stroke="{color}" stroke-dasharray="2 3"/>'
        f'<g fill="{color}">{dots}<circle cy="{-ORBIT_WIDTH:g}" r="5"/></g>'
    )


def eccentric_anomaly_rad(mean_anomaly_rad: np.ndarray) -> np.ndarray:
    """Solve Kepler's equation, E - e sin(E) = M, by Newton's method: where the satellite is at a time."""
    anomaly = np.asarray(mean_anomaly_rad) + ECCENTRICITY * np.sin(mean_anomaly_rad)
    for _ in range(20):
        error = anomaly - ECCENTRICITY * np.sin(anomaly) - mean_anomaly_rad
        anomaly = anomaly - error / (1 - ECCENTRICITY * np.cos(anomaly))
    return anomaly


def numbers() -> dict[str, float]:
    """Return what the loop shows."""
    return {
        "apogee_drift_45deg_deg_per_day": apogee_drift(OTHER_INCLINATION_deg),
        "critical_inclination_deg": CRITICAL_INCLINATION_deg,
        "days_shown": days_shown(),
        "days_per_second": days_shown() / DURATION_S,
        "duration_s": DURATION_S,
    }


def make(output_dir: Path) -> list[Path]:
    """Write `apogee-stays.svg`, the still picture `apogee-stays-still.svg`, and the numbers."""
    return write_svg_files(
        output_dir,
        "apogee-stays",
        {"": draw(is_moving=True), "-still": draw(is_moving=False)},
        command=figure_command("apogee-stays"),
        numbers=numbers(),
    )

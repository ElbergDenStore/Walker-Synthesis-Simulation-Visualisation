"""Moving picture: an orbit that begins as a circle sinks in the north and rises in the south, and comes back.

    walkersim figure north-lower --output src/walkersim/web/static/loops

Both orbits have the same height and inclination. Each is seen face on: the picture lies in the orbital plane,
with the northernmost place of the orbit up. The Earth is not quite alike in north and south (J3), which over
weeks moves the whole circle away from the Earth's centre.

On the left the orbit began around that centre and is left alone. Its own centre goes around that of the
frozen orbit, out to twice the shift and back, as fast as the flattened Earth turns an ellipse
(`shift_south_m`). On the right is the frozen orbit, where the two effects balance.

The Earth and the orbit height are to scale. Only the shift is enlarged, `ENLARGED` times. An orbit this close
to a circle is a circle with a moved centre, to within 15 m. Left out is what the flattening does within each
orbit, 1.4 km up and down, alike in north and south.
"""

from pathlib import Path

from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import apogee_drift_deg_per_day, frozen_shift_m, shift_south_m
from walkersim.plotting.figures.loop_parts import (
    BLUE,
    ORANGE,
    SEA,
    SOFT,
    WHITE,
    WIDTH,
    Clock,
    svg_document,
    text,
    write_svg_files,
)
from walkersim.plotting.figures.output import figure_command

ORBIT_HEIGHT_m = 1000e3
INCLINATION_deg = 75.0

DURATION_S = 12.0
"""In this time the orbit on the left is back where it began, so the loop closes by itself."""
NUM_LABELS = 18
STILL_AT = 0.5
"""The orbit on the left is then farthest from the circle."""

ENLARGED = 50
ORBIT_RADIUS = 82.0
"""In the units of the drawing."""
UNITS_PER_m = ORBIT_RADIUS / (EARTH_RADIUS_EQUATOR_m + ORBIT_HEIGHT_m)
EARTH_RADIUS = EARTH_RADIUS_EQUATOR_m * UNITS_PER_m
LEFT_CENTER, RIGHT_CENTER = (WIDTH / 4, 152.0), (3 * WIDTH / 4, 152.0)


def turn_deg_per_day() -> float:
    """Return how fast the flattened Earth turns an ellipse in the plane of these orbits."""
    orbit_radius_m = EARTH_RADIUS_EQUATOR_m + ORBIT_HEIGHT_m
    return float(apogee_drift_deg_per_day(orbit_radius_m, 0, INCLINATION_deg))


def days_shown() -> float:
    """Return after how many days the orbit that is left alone is a circle again."""
    return 360 / abs(turn_deg_per_day())


def shift_km(day: float) -> float:
    """Return how much lower in the north, and higher in the south, the orbit on the left is."""
    return float(shift_south_m(ORBIT_HEIGHT_m, INCLINATION_deg, day)) / 1e3


def frozen_shift_km() -> float:
    """Return the same for the frozen orbit."""
    return float(frozen_shift_m(INCLINATION_deg)) / 1e3


def draw(is_moving: bool) -> str:
    """Return the drawing as SVG, moving or as the still picture."""
    clock = Clock(DURATION_S, STILL_AT, is_moving)
    days = [days_shown() * step / NUM_LABELS for step in range(NUM_LABELS)]
    shifts = [f"{shift_km(day):.0f} km" for day in days]
    left, right = LEFT_CENTER[0], RIGHT_CENTER[0]
    return svg_document(
        "Two orbits, each seen face on",
        [
            text(left, 24, "A circle, left alone"),
            clock.changing_text(left, 48, [f"{shift} lower" for shift in shifts], BLUE),
            _earth(LEFT_CENTER),
            _orbit_left_alone(clock),
            clock.changing_text(left, 264, [f"{shift} higher" for shift in shifts], BLUE),
            clock.changing_text(left, 288, [f"Day {day:.0f}" for day in days], WHITE),
            text(right, 24, "A frozen orbit"),
            text(right, 48, f"{frozen_shift_km():.0f} km lower", ORANGE),
            _earth(RIGHT_CENTER),
            _frozen_orbit(),
            text(right, 264, f"{frozen_shift_km():.0f} km higher", ORANGE),
            text(right, 288, f"Shift drawn {ENLARGED} times too large", SOFT),
        ],
    )


def _earth(center: tuple[float, float]) -> str:
    """Return the Earth with its equator, and the circle around its centre from which the orbits depart."""
    x, y = center
    return (
        f'<circle cx="{x:g}" cy="{y:g}" r="{EARTH_RADIUS:.1f}" fill="{SEA}"/>'
        f'<path d="M{x - EARTH_RADIUS:.1f} {y:g}H{x + EARTH_RADIUS:.1f}" stroke="{SOFT}" '
        'stroke-dasharray="4 4"/>'
        f'<circle cx="{x:g}" cy="{y:g}" r="{ORBIT_RADIUS:g}" stroke="{SOFT}" stroke-dasharray="2 4"/>'
        + text(x, y - 46, "north", SOFT)
        + text(x, y + 54, "south", SOFT)
    )


def _orbit_left_alone(clock: Clock) -> str:
    """Return the orbit that begins as the circle, and whose centre goes around that of the frozen orbit."""
    x, y = LEFT_CENTER
    shift = frozen_shift_km() * 1e3 * UNITS_PER_m * ENLARGED
    orbit = f'<circle cy="{-shift:.2f}" r="{ORBIT_RADIUS:g}" stroke="{BLUE}" stroke-width="2"/>'
    return clock.turning(orbit, (x, y + shift), turn_deg_per_day() * days_shown())


def _frozen_orbit() -> str:
    x, y = RIGHT_CENTER
    shift = frozen_shift_km() * 1e3 * UNITS_PER_m * ENLARGED
    return (
        f'<circle cx="{x:g}" cy="{y + shift:.2f}" r="{ORBIT_RADIUS:g}" stroke="{ORANGE}" stroke-width="2"/>'
    )


def numbers() -> dict[str, float]:
    """Return what the loop shows."""
    return {
        "orbit_height_km": ORBIT_HEIGHT_m / 1e3,
        "inclination_deg": INCLINATION_deg,
        "greatest_shift_km": shift_km(days_shown() / 2),
        "frozen_shift_km": frozen_shift_km(),
        "days_shown": days_shown(),
        "days_per_second": days_shown() / DURATION_S,
        "shift_enlarged": ENLARGED,
        "duration_s": DURATION_S,
    }


def make(output_dir: Path) -> list[Path]:
    """Write `north-lower.svg`, the still picture `north-lower-still.svg`, and the numbers."""
    return write_svg_files(
        output_dir,
        "north-lower",
        {"": draw(is_moving=True), "-still": draw(is_moving=False)},
        command=figure_command("north-lower"),
        numbers=numbers(),
    )

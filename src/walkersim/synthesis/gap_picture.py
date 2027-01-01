"""The picture of a gap: the constellation at that moment, seen from above the place."""

from pathlib import Path

from walkersim.config.simulation import SimulationConfig
from walkersim.exact_coverage.exact_check import ZoneRequirement
from walkersim.synthesis.evaluation import Rejection
from walkersim.synthesis.exact_gap import users_around_gap

CAMERA_DISTANCE_M = 9_500e3
"""From the Earth's centre: near enough to see the footprints around a gap."""
NUM_USERS_AROUND_GAP = 800
"""About 240 km apart in the region from 55 to 84 degrees north."""

WORST_GAP = "Worst Gap"
"""In the legend, the ring around the place of the gap, which can be too small to be seen otherwise."""


def check_picture_path(path: Path) -> None:
    """Raise a ValueError if no picture can be written to this path."""
    # Matplotlib is imported only to draw.
    from walkersim.plotting.save import check_figure_path

    check_figure_path(path)


def draw_gap(
    simulation: SimulationConfig,
    zone: ZoneRequirement | None,
    rejection: Rejection,
    path: Path,
    command: str,
    explanation: str,
    min_satellites_in_view: int,
) -> None:
    """Draw the constellation at the moment of a gap, seen from above it.

    `explanation` goes into the JSON file beside the picture.

    After a sampled search `zone` is None, and the users are those of the stage that found the gap. After an
    exact one, one user stands at the place found, and others around it show what is covered.
    """
    # The viewer needs PyVista, which takes a second to import.
    from walkersim.plotting.viewer import render_constellation
    from walkersim.plotting.viewer_scene import Camera, ViewOptions

    users = None
    if zone is not None:
        users = users_around_gap(zone, rejection, NUM_USERS_AROUND_GAP)
        explanation += (
            f"\nThe last user stands at that place. The {NUM_USERS_AROUND_GAP} others are spread over the "
            "region to show what is covered; the search did not use them."
        )
    render_constellation(
        simulation,
        path,
        command=command,
        options=ViewOptions(
            time_s=rejection.seconds_since_start,
            users="covered",
            min_satellites_in_view=min_satellites_in_view,
            mark_center=WORST_GAP,
        ),
        camera=Camera(
            latitude_deg=rejection.latitude_deg,
            longitude_deg=rejection.longitude_deg,
            distance_m=CAMERA_DISTANCE_M,
        ),
        users=users,
        notes=explanation,
    )

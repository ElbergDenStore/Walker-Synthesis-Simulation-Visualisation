"""Show a constellation in 3D: in a window (`view_constellation`) or as a PNG (`render_constellation`).

    config = load_preset("default_walker_star")
    view_constellation(config)
    render_constellation(config, "runs/star.png", camera=Camera.over_pole(), command="python example.py")

From the command line, with a preset or a configuration file:

    walkersim view default_walker_star --pole --output runs/star.png

viewer_scene.py holds what is drawn, `ViewOptions` and `Camera`.
"""

import argparse
import dataclasses
import os
import shlex
import sys
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path

import numpy as np
import pyvista as pv
from matplotlib import pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config import SimulationConfig, load_config_or_preset
from walkersim.config.backhaul import describe_backhaul
from walkersim.plotting.in_view_option import add_in_view_option
from walkersim.plotting.plain_words import constellation_in_words
from walkersim.plotting.save import check_figure_path, save_figure
from walkersim.plotting.style import (
    FIGURE_SIZE_IN,
    FONT_SIZE_PT,
    RESOLUTION_DPI,
    apply_style,
    axis_label,
    figure_title,
)
from walkersim.plotting.viewer_scene import (
    NOT_COVERED_COLOR,
    Camera,
    Scene,
    ViewOptions,
    visible_count_colormap,
)
from walkersim.simulate import users_from_config
from walkersim.users import Users

# The part of the figure below the title, which the 3D image fills
IMAGE_HEIGHT_SHARE = 0.83
LINES_ABOVE_IMAGE = 3  # of a title in the normal font size
WINDOW_SIZE_PX = (1200, 900)


def build_scene(
    config: SimulationConfig,
    options: ViewOptions,
    camera: Camera,
    users: Users | None = None,
    *,
    off_screen: bool,
    size_px: tuple[int, int],
) -> Scene:
    """Return the scene at `options.time_s`, drawn in a new plotter: `scene.plotter`.

    `users` replaces the users of the configuration, for example by the single one that has a gap.
    """
    if options.users != "none" and users is None:
        users = users_from_config(config)
    plotter = pv.Plotter(off_screen=off_screen, window_size=size_px)
    plotter.enable_anti_aliasing("ssaa")  # draws at twice the size and scales down
    scene = Scene(plotter, config, options, users)
    scene.draw(options.time_s)
    scene.place_camera(camera, options.time_s)
    return scene


def render_constellation(
    config: SimulationConfig,
    path: str | Path,
    *,
    command: str,
    options: ViewOptions | None = None,
    camera: Camera | None = None,
    users: Users | None = None,
    notes: str | None = None,
) -> Path:
    """Write the scene as a PNG with its sidecar, without a display, and return the path of the PNG.

    The camera is over the region of interest unless given. `command` is the command that makes the image
    again, and `notes` is written to the sidecar.
    """
    options = options or ViewOptions()
    camera = camera or Camera.over_region(config)
    width_in, height_in = FIGURE_SIZE_IN
    size_px = (round(width_in * RESOLUTION_DPI), round(height_in * RESOLUTION_DPI * IMAGE_HEIGHT_SHARE))
    scene = build_scene(config, options, camera, users, off_screen=True, size_px=size_px)
    try:
        image = scene.plotter.screenshot(return_img=True)
    finally:
        scene.plotter.close()

    figure = _figure_around(image, scene, _title(config, options), options.mark_center)
    settings = {
        "simulation": dataclasses.asdict(dataclasses.replace(config, link=None)),
        "view": dataclasses.asdict(options),
        "camera": dataclasses.asdict(camera),
    }
    if users is not None:
        # The places drawn take the place of the configured users, which are not in the picture.
        del settings["simulation"]["users"]
        settings["users"] = dataclasses.asdict(users)
    shows_configured_users = options.users != "none" and users is None
    renderer = f"rendered with PyVista {pv.__version__}, VTK {pv.vtk_version_info}"
    save_figure(
        figure,
        path,
        command=command,
        config=settings,
        seed=config.users.seed_used if shows_configured_users else None,
        notes=f"{notes} {renderer}" if notes else renderer,
    )
    plt.close(figure)
    return Path(path)


def view_constellation(
    config: SimulationConfig,
    *,
    options: ViewOptions | None = None,
    camera: Camera | None = None,
    users: Users | None = None,
) -> None:
    """Open a window with the scene and a slider for the time, and return when it is closed.

    Drag to turn the view, scroll to come closer.
    """
    if not _has_display():
        raise RuntimeError("there is no display to open a window on; write a PNG instead (--output)")
    options = options or ViewOptions()
    camera = camera or Camera.over_region(config)
    scene = build_scene(config, options, camera, users, off_screen=False, size_px=WINDOW_SIZE_PX)
    add_window_controls(scene, config, options)
    scene.plotter.show()


def add_window_controls(scene: Scene, config: SimulationConfig, options: ViewOptions) -> None:
    """Add the title, the legend and the time slider to an interactive scene."""

    def show_legend() -> None:
        entries = [{"label": label, "color": color} for label, color, _ in scene.legend_entries()]
        if options.users == "visible_count":
            colormap = visible_count_colormap(scene.max_visible_count)
            entries += [
                {"label": f"User Seeing {count}", "color": colormap(count)[:3]}
                for count in range(scene.max_visible_count + 1)
            ]
        scene.plotter.add_legend(entries, bcolor="white", face="circle", loc="upper left")

    def show_time(time_s: float) -> None:
        scene.draw(time_s)
        show_legend()
        title = _title(config, dataclasses.replace(options, time_s=time_s))
        title = title.replace(" | ", "    ")  # VTK would start a new column at "|"
        scene.plotter.add_text(title, name="title", position="upper_right", font_size=10, color="black")

    scene.plotter.add_slider_widget(
        show_time,
        rng=(0, max(config.duration_s, options.time_s)),
        value=options.time_s,
        title="Time (s)",
        fmt="%.0f",
        style="modern",
        color="black",
        pointa=(0.25, 0.08),
        pointb=(0.75, 0.08),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    """Show the constellation of a configuration file or a preset, in a window or as a PNG."""
    arguments = sys.argv[1:] if arguments is None else list(arguments)
    parsed = _parse_arguments(arguments)
    try:
        config = load_config_or_preset(parsed.config, SimulationConfig)
        if parsed.output is None and not _has_display():
            raise ValueError(
                "there is no display to open a window on; add --output FILE.png to write an image"
            )
        if parsed.output is not None:
            check_figure_path(parsed.output)
    except (ValueError, OSError) as error:
        print(f"walkersim view: {error}", file=sys.stderr)
        return 1

    camera = Camera.over_pole() if parsed.pole else Camera.over_region(config)
    if parsed.camera:
        camera = Camera(latitude_deg=parsed.camera[0], longitude_deg=parsed.camera[1])
    if parsed.distance_km:
        camera = dataclasses.replace(camera, distance_m=parsed.distance_km * 1e3)
    options = ViewOptions(
        time_s=parsed.time_s,
        footprints=parsed.footprints,
        users=parsed.users,
        min_satellites_in_view=parsed.min_satellites_in_view,
        region=parsed.region,
        flight_directions=parsed.directions,
        frame=parsed.frame,
        map_resolution=parsed.map,
        plain_words=parsed.plain,
    )
    if parsed.output is None:
        view_constellation(config, options=options, camera=camera)
    else:
        command = shlex.join(["walkersim", "view", *arguments])
        path = render_constellation(config, parsed.output, command=command, options=options, camera=camera)
        print(f"Wrote {path}")
    return 0


def _parse_arguments(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="walkersim view", description="Show a constellation in 3D")
    parser.add_argument("config", help="simulation configuration (.toml) or the name of a preset")
    parser.add_argument("--output", type=Path, help="write this PNG instead of opening a window")
    parser.add_argument("--time-s", type=float, default=0.0, help="instant shown, seconds after the start")
    parser.add_argument(
        "--footprints", action=argparse.BooleanOptionalAction, default=True, help="outline the footprints"
    )
    parser.add_argument(
        "--users",
        choices=("none", "covered", "visible_count"),
        default="none",
        help="how to colour the users",
    )
    add_in_view_option(parser)
    parser.add_argument(
        "--region", action="store_true", help="draw the southern and northern edge of the region"
    )
    parser.add_argument("--directions", action="store_true", help="draw the satellites' flight directions")
    parser.add_argument("--frame", choices=("earth_fixed", "inertial"), default="earth_fixed")
    parser.add_argument("--map", choices=("110m", "50m", "10m"), default="110m", help="map resolution")
    parser.add_argument(
        "--plain", action="store_true", help="title and legend for people who do not work with satellites"
    )
    place = parser.add_mutually_exclusive_group()
    place.add_argument("--pole", action="store_true", help="look down on the North Pole")
    place.add_argument(
        "--camera", type=float, nargs=2, metavar=("LATITUDE", "LONGITUDE"), help="look down on this place"
    )
    parser.add_argument("--distance-km", type=float, help="camera distance from the Earth's centre")
    return parser.parse_args(arguments)


def _figure_around(image: np.ndarray, scene: Scene, title: str, mark_center: str) -> Figure:
    """Return a figure of the house size with a title, the 3D image below it, and a legend."""
    apply_style()
    figure = plt.figure(layout="none")
    num_lines = title.count("\n") + 1
    font_size_pt = FONT_SIZE_PT * min(1, LINES_ABOVE_IMAGE / num_lines)
    figure.text(0.5, 0.985, title, ha="center", va="top", weight="bold", fontsize=font_size_pt)

    # The image has as many pixels as this area, so Matplotlib does not resample it.
    axes = figure.add_axes((0, 0, 1, IMAGE_HEIGHT_SHARE))
    axes.imshow(image, interpolation="none", aspect="auto")
    axes.set_axis_off()

    shapes = {"line": {"linewidth": 2}, "point": {"linestyle": "none", "marker": "o"}}
    shapes["arrow"] = {"linestyle": "none", "marker": r"$\rightarrow$", "markersize": 14}
    handles = [
        Line2D([], [], label=label, color=color, **shapes[shape])
        for label, color, shape in scene.legend_entries()
    ]
    if mark_center:
        ring = {"marker": "o", "markersize": 16, "markerfacecolor": "none", "markeredgewidth": 2}
        handles += axes.plot(
            0.5,
            0.5,
            transform=axes.transAxes,
            color=NOT_COVERED_COLOR,
            linestyle="none",
            label=mark_center,
            **ring,
        )
    axes.legend(handles=handles, loc="lower left", handlelength=1.2)
    if scene.max_visible_count is not None:
        _add_count_colorbar(figure, scene.max_visible_count)
    return figure


def _add_count_colorbar(figure: Figure, max_visible_count: int) -> None:
    colors = ScalarMappable(
        Normalize(-0.5, max_visible_count + 0.5), visible_count_colormap(max_visible_count)
    )
    colorbar_axes = figure.add_axes((0.89, 0.12, 0.025, 0.6))
    figure.colorbar(
        colors,
        cax=colorbar_axes,
        ticks=range(max_visible_count + 1),
        label=axis_label("visible satellites", None),
    )


def _title(config: SimulationConfig, options: ViewOptions) -> str:
    """Return the title with every setting that changes the image, or in plain words what it is."""
    if options.plain_words:
        return f"{constellation_in_words(config)}\nOne moment, seen from above"
    constellation = config.constellation
    subject = f"Walker {constellation.kind} {constellation.num_planes}×{constellation.sats_per_plane}"
    parameters = {
        "orbit height": f"{constellation.orbit_height_m / 1e3:g} km",
        "inclination": f"{full_angle(constellation.inclination_deg)}°",
    }
    if constellation.kind == "delta":
        parameters["phasing"] = f"{constellation.phasing:g}"
    # The plane spacing of a star depends on the latitude where its seam closes and on the minimum elevation.
    elif constellation.seam_latitude_deg is not None:
        parameters["seam latitude"] = latitude_text(constellation.seam_latitude_deg)
    else:
        parameters["min. latitude"] = latitude_text(min(config.latitude_range_deg))
    if constellation.kind == "star" or options.footprints or options.users != "none":
        parameters["min. elevation"] = f"{config.min_elevation_deg:g}°"
    if config.backhaul is not None:
        parameters["backhaul"] = describe_backhaul(config.backhaul)
    time = config.start_time_utc + timedelta(seconds=options.time_s)
    parameters["time"] = f"{time:%Y-%m-%d %H:%M:%S} UTC"
    return figure_title(subject, parameters)


def _has_display() -> bool:
    """Return whether a window can be opened. Only Linux names its display in the environment."""
    return sys.platform != "linux" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


if __name__ == "__main__":
    raise SystemExit(main())

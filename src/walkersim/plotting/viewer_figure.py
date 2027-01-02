"""The figure around the 3D image: the title above it, and the legend, beside the globe if there is room."""

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize, to_rgb
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.lines import Line2D

from walkersim.plotting.style import FIGURE_SIZE_IN, FONT_SIZE_PT, RESOLUTION_DPI, apply_style, axis_label
from walkersim.plotting.viewer_scene import NOT_COVERED_COLOR, Scene, visible_count_colormap

IMAGE_HEIGHT_SHARE = 0.83
"""The part of the figure below the title, which the 3D image fills."""
IMAGE_SIZE_PX = (
    round(FIGURE_SIZE_IN[0] * RESOLUTION_DPI),
    round(FIGURE_SIZE_IN[1] * RESOLUTION_DPI * IMAGE_HEIGHT_SHARE),
)
LINES_ABOVE_IMAGE = 3  # of a title in the normal font size
COLORBAR_LEFT = 0.89
"""Where the colour bar begins, as a share of the width."""
ROOM_AROUND_GLOBE_PX = 15
COLOR_TOLERANCE = 8
"""Of 255. The middle of a line or a point has its colour exactly; only the edges are mixed with others."""


def figure_around(image: np.ndarray, scene: Scene, title: str, mark_center: str) -> Figure:
    """Return a figure of the house size with a title, the 3D image `[row, column, rgb]` below it, and a
    legend of what can be seen in the image. `mark_center` is what the legend calls a ring around the middle
    of the image; without it there is none."""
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
        if _is_in_image(color, image)
    ]
    if mark_center:
        handles += _ring_in_the_middle(axes, mark_center)
    legend = axes.legend(
        handles=handles,
        loc="lower left",
        handlelength=1.2,
        bbox_to_anchor=(0, 0),
        bbox_transform=figure.transFigure,  # it stays in the corner when the image moves
    )
    has_colorbar = scene.max_visible_count is not None
    _move_globe_beside(legend, axes, image, right_end=COLORBAR_LEFT if has_colorbar else 1.0)
    if has_colorbar:
        _add_count_colorbar(figure, scene.max_visible_count)
    return figure


def _is_in_image(color: str, image: np.ndarray) -> bool:
    """Return whether something of this colour can be seen. In a close view, the orbits and the satellites can
    be outside of the picture."""
    away = np.abs(image.astype(int) - np.round(255 * np.array(to_rgb(color))))
    return bool((away.max(axis=-1) <= COLOR_TOLERANCE).any())


def _ring_in_the_middle(axes: Axes, label: str) -> list[Line2D]:
    """Draw the ring that shows where a small gap is, and return it for the legend."""
    return axes.plot(
        0.5,
        0.5,
        transform=axes.transAxes,
        color=NOT_COVERED_COLOR,
        linestyle="none",
        label=label,
        marker="o",
        markersize=16,
        markerfacecolor="none",
        markeredgewidth=2,
    )


def _move_globe_beside(legend: Legend, axes: Axes, image: np.ndarray, right_end: float) -> None:
    """Move the image to the right, if that is how the legend does not cover the globe.

    It moves over the empty columns at its sides only, up to `right_end`, a share of the width. In a close
    view there are none, and the legend stays on the picture."""
    drawn_columns = np.flatnonzero((image < 255).any(axis=(0, 2)))
    if len(drawn_columns) == 0:
        return
    width_px = image.shape[1]
    legend_ends_px = legend.get_window_extent().x1 / axes.figure.bbox.width * width_px
    missing_px = legend_ends_px + ROOM_AROUND_GLOBE_PX - drawn_columns[0]
    free_px = right_end * width_px - ROOM_AROUND_GLOBE_PX - drawn_columns[-1]
    moved_px = max(round(min(missing_px, free_px)), 0)
    axes.set_position((moved_px / width_px, 0, 1, IMAGE_HEIGHT_SHARE))


def _add_count_colorbar(figure: Figure, max_visible_count: int) -> None:
    colors = ScalarMappable(
        Normalize(-0.5, max_visible_count + 0.5), visible_count_colormap(max_visible_count)
    )
    colorbar_axes = figure.add_axes((COLORBAR_LEFT, 0.12, 0.025, 0.6))
    figure.colorbar(
        colors,
        cax=colorbar_axes,
        ticks=range(max_visible_count + 1),
        label=axis_label("visible satellites", None),
    )

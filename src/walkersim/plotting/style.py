"""How every figure looks: size, font, colours, labels and titles (decision D20 in PLAN.md).

Call `apply_style()` once before making a figure, and write its text with `axis_label`, `figure_title` and
`add_colorbar`. Save it with `walkersim.plotting.save.save_figure`.
"""

import textwrap
from collections.abc import Mapping

import matplotlib as mpl
from cycler import cycler
from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colorbar import Colorbar

FIGURE_SIZE_IN = (6.0, 4.0)
RESOLUTION_DPI = 300

# The first font that is installed is used. Tinos, Liberation Serif, Nimbus Roman and TeX Gyre Termes have the
# letter widths of Times New Roman. STIXGeneral comes with Matplotlib, so the search always succeeds.
SERIF_FONTS = (
    "Times New Roman",
    "Tinos",
    "Liberation Serif",
    "Nimbus Roman",
    "TeX Gyre Termes",
    "STIXGeneral",
)
FONT_SIZE_PT = 13
LEGEND_FONT_SIZE_PT = 11

# For values: low is blue, high is yellow.
COLORMAP = "viridis"

# For separate series, in this order. The colours stay distinct for colour-blind readers.
BLUE = "#0072BD"
ORANGE = "#D95319"
GREEN = "#009E73"
PURPLE = "#AA4499"
SERIES_COLORS = (BLUE, ORANGE, GREEN, PURPLE)

LINE_WIDTH_PT = 2.0
TICK_LABEL_DISTANCE_PT = 7  # where labels of two axes would touch in the corner: tick_params(pad=...)
MARKER_SIZE_PT = 6.0
GRID_COLOR = "#DDDDDD"

PARAMETERS_PER_TITLE_LINE = 3
LETTERS_PER_PARAMETER_LINE = 72  # so that an inclination of 16 digits is not cut off at the edge
PARAMETERS_WITH_OWN_LINE = ("backhaul",)  # too long to share a line with others
LETTERS_PER_TITLE_LINE = 62
LOWERCASE_WORDS = {
    "a",
    "an",
    "and",
    "at",
    "by",
    "for",
    "from",
    "in",
    "of",
    "on",
    "or",
    "per",
    "the",
    "to",
    "with",
}


def resolved_font() -> str:
    """Return the first font of `SERIF_FONTS` that Matplotlib finds on this machine."""
    installed = set(font_manager.get_font_names())
    return next(font for font in SERIF_FONTS if font in installed)


def apply_style() -> None:
    """Make the project's style the default for every figure created from now on."""
    mpl.rcParams.update(
        {
            "figure.figsize": FIGURE_SIZE_IN,
            "figure.dpi": 100,  # on screen only; save_figure uses RESOLUTION_DPI
            # Fits the labels inside the figure. Cropping at saving time would change the size of the PNG.
            "figure.constrained_layout.use": True,
            "savefig.bbox": "standard",
            "font.family": [resolved_font()],
            "mathtext.fontset": "stix",
            "font.size": FONT_SIZE_PT,
            "legend.fontsize": LEGEND_FONT_SIZE_PT,
            "axes.titlesize": FONT_SIZE_PT,
            "axes.titleweight": "bold",
            "axes.labelweight": "bold",
            "image.cmap": COLORMAP,
            "axes.prop_cycle": cycler(color=SERIES_COLORS),
            "lines.linewidth": LINE_WIDTH_PT,
            "lines.markersize": MARKER_SIZE_PT,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": GRID_COLOR,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "legend.loc": "best",
            "legend.fancybox": False,
            "legend.framealpha": 1.0,
            "legend.edgecolor": "black",
        }
    )


def title_case(text: str) -> str:
    """Capitalise the important words: "satellites per plane" becomes "Satellites per Plane".

    Only first letters change, so `PFD` stays as it is. Both halves of a hyphenated word are capitalised.
    Words with a formula (`$...$`) are left alone.
    """
    words = []
    for word in text.split():
        is_minor = bool(words) and word in LOWERCASE_WORDS
        if not is_minor and "$" not in word:
            word = "-".join(part[:1].upper() + part[1:] for part in word.split("-"))
        words.append(word)
    return " ".join(words)


def axis_label(quantity: str, unit: str | None) -> str:
    """Return a label such as "Orbit Height (km)".

    `unit` has no default, so that leaving it out is a choice: pass None for a count or a ratio.
    """
    label = title_case(quantity)
    return label if unit is None else f"{label} ({unit})"


def figure_title(subject: str, parameters: Mapping[str, str]) -> str:
    """Return a title with the subject on the first line and the parameters below it.

    `parameters` maps a name to its value with unit, for example `{"Orbit Height": "1000 km"}`. Name every
    parameter that changes the result, and none that does not.
    """
    entries = [
        f"{title_case(name)}: {value}"
        for name, value in parameters.items()
        if name not in PARAMETERS_WITH_OWN_LINE
    ]
    lines = _parameter_lines(entries)
    for name in PARAMETERS_WITH_OWN_LINE:
        if name in parameters:
            lines += textwrap.wrap(f"{title_case(name)}: {parameters[name]}", LETTERS_PER_TITLE_LINE)
    return "\n".join([title_case(subject), *lines])


def _parameter_lines(entries: list[str]) -> list[str]:
    """Put as many parameters on each line as the two limits above allow."""
    lines: list[str] = []
    num_on_line = 0
    for entry in entries:
        extended = f"{lines[-1]} | {entry}" if lines else entry
        if lines and num_on_line < PARAMETERS_PER_TITLE_LINE and len(extended) <= LETTERS_PER_PARAMETER_LINE:
            lines[-1] = extended
            num_on_line += 1
        else:
            lines.append(entry)
            num_on_line = 1
    return lines


def add_colorbar(mappable: ScalarMappable, axes: Axes, quantity: str, unit: str | None) -> Colorbar:
    """Add the standard colour bar to the right of `axes`, labelled like an axis.

    `mappable` is what the plotting call returned, for example the result of `axes.scatter(...)`.
    """
    # Without `panchor`, a map with a fixed shape is pushed to the right, next to the bar, instead of centred.
    return axes.figure.colorbar(mappable, ax=axes, pad=0.02, panchor=False, label=axis_label(quantity, unit))

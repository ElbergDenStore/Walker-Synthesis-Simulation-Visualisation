"""The figure of `docs/regional.md`: what each kind of design costs to serve one region, in satellites and in
distance. It is drawn from the tables of the four studies that the page sums up.

    walkersim figure regional-overview

Filled marks are designs for the Nordic countries up to the Pole with 20 degrees of minimum elevation. Open
marks are real systems, each for the region that it serves, which is another one. What is drawn is written
into the JSON file beside the picture, where the page and its test find it too.
"""

from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from walkersim.constants import SPEED_OF_LIGHT_m_s
from walkersim.geometry.satellite_view import slant_range_m
from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures.lingering_orbits import GRAY
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.figures.stored_sweeps import REPOSITORY
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import BLUE, GREEN, ORANGE, PURPLE, apply_style, axis_label, figure_title

DATA = REPOSITORY / "data"
REGION = "Nordic countries to the Pole"
MIN_ELEVATION_deg = 20.0
COMPARED_WITH_km = 1000.0
"""The height of the low satellite whose loss the others are compared with."""
SMALL_PT = 9


WALKER = "Smallest Walker constellation for the band"
OWN_TRACK = "Low, for the region alone, at six heights: no saving"
CIRCLE = "Higher circle that repeats its track"
ELLIPSE = "Ellipse whose apogee stays in the north"
HELD = "Ellipse whose apogee engines must hold"
REAL = "Real system, for its own region"
LOOKS = {
    WALKER: {"marker": "o", "color": BLUE, "markersize": 9},
    OWN_TRACK: {"marker": "D", "color": ORANGE, "markersize": 4},
    CIRCLE: {"marker": "^", "color": GREEN, "markersize": 8},
    ELLIPSE: {"marker": "s", "color": PURPLE, "markersize": 7},
    HELD: {"marker": "v", "color": GRAY, "markersize": 8},
    REAL: {"marker": "o", "color": "black", "markersize": 8, "markerfacecolor": "none"},
}


LEFT_OUT = ((ELLIPSE, "6 h"), (HELD, "16 h"), (HELD, "24 h"))
"""Marks that would lie on others. The page names them below the figure, with the roundest 24-hour ellipse."""


class Mark(NamedTuple):
    """One constellation in the figure."""

    kind: str
    name: str
    num_sats: int
    farthest_km: float
    """The longest distance to the satellite that serves. Of a low circle it is that at the minimum
    elevation."""


class LowOrbitCost(NamedTuple):
    """Of a satellite on a low circle that stands at the minimum elevation."""

    farthest_km: float
    delay_ms: float
    """To the satellite and back to the ground."""
    extra_loss_dB: float
    """Free-space loss, more than from a satellite at 1000 km at the same elevation."""


def low_orbit_cost(orbit_height_km: float, min_elevation_deg: float = MIN_ELEVATION_deg) -> LowOrbitCost:
    """Return what the longest distance from a low circle costs."""
    farthest_m, compared_m = (
        float(slant_range_m(height_km * 1e3, min_elevation_deg))
        for height_km in (orbit_height_km, COMPARED_WITH_km)
    )
    return LowOrbitCost(
        farthest_km=farthest_m / 1e3,
        delay_ms=2 * farthest_m / SPEED_OF_LIGHT_m_s * 1e3,
        extra_loss_dB=20 * float(np.log10(farthest_m / compared_m)),
    )


def marks() -> list[Mark]:
    """Return all constellations of the figure, from the stored tables."""
    return [*_low_designs(), *_high_designs(), *_real_systems()]


def _low_designs() -> Iterable[Mark]:
    for kind, table, number in (
        (WALKER, "regional_ellipses/walker.csv", "num_sats"),
        (OWN_TRACK, "regional_designs/outlines.csv", "regional_sats"),
    ):
        for row in _of_region(table):
            height_km = float(row["orbit_height_km"])
            yield Mark(kind, f"{height_km:.0f} km", int(row[number]), low_orbit_cost(height_km).farthest_km)


def _high_designs() -> Iterable[Mark]:
    for row in _of_region("regional_ellipses/fewest.csv"):
        period, _, shape = row["orbit"].partition(", ")
        kind = {"circle": CIRCLE, "still apogee": ELLIPSE, "held apogee": HELD}.get(shape)
        if kind and row["num_sats"] and (kind, period) not in LEFT_OUT:
            yield Mark(kind, period, int(row["num_sats"]), float(row["farthest_km"]))


def _real_systems() -> Iterable[Mark]:
    for row in read_rows(DATA / "real_regional/beside_walker.csv"):
        yield Mark(REAL, row["system"], int(row["num_sats"]), float(row["range_km_farthest"]))
    planes = [
        row for row in read_rows(DATA / "real_regional/planes_by_height.csv") if row["period"] == "today"
    ]
    middle_km = float(np.mean([float(row["orbit_height_km"]) for row in planes]))
    yield Mark(
        REAL, "OneWeb", sum(int(row["num_sats"]) for row in planes), low_orbit_cost(middle_km).farthest_km
    )


def _of_region(table: str) -> list[dict[str, str]]:
    return [
        row
        for row in read_rows(DATA / table)
        if row["region"] == REGION and float(row["min_elevation_deg"]) == MIN_ELEVATION_deg
    ]


LABELS = {
    (WALKER, "550 km"): ("550 km: {n}", (10, 2)),
    (WALKER, "1000 km"): ("1000 km: {n}", (-10, -12)),
    (WALKER, "1200 km"): ("1200 km: {n}", (-10, -14)),
    (OWN_TRACK, "858 km"): ("858 km: {n}", (-8, -3)),
    (OWN_TRACK, "1646 km"): ("1646 km: {n}", (8, -3)),
    (CIRCLE, "3 h"): ("3 h: {n}", (-8, -14)),
    (CIRCLE, "4 h"): ("4 h: {n}", (-8, -14)),
    (CIRCLE, "6 h"): ("6 h: {n}", (-10, -4)),
    (CIRCLE, "8 h"): ("8 h: {n}", (0, 9)),
    (CIRCLE, "12 h"): ("12 h, as GPS flies: {n}", (-8, -15)),
    (CIRCLE, "24 h"): ("24 h: {n}", (0, 9)),
    (ELLIPSE, "8 h"): ("8 h: {n}", (0, 9)),
    (ELLIPSE, "12 h"): ("12 h: {n}", (8, -4)),
    (ELLIPSE, "16 h"): ("16 h: {n}", (0, -17)),
    (ELLIPSE, "24 h"): ("24 h: {n}", (0, -17)),
    (HELD, "8 h"): ("8 h: {n}", (0, -16)),
    (HELD, "12 h"): ("12 h: {n}", (0, -16)),
    (REAL, "OneWeb"): ("OneWeb, a whole band: {n}", (10, -3)),
    (REAL, "O3b"): ("O3b, 40° S to 40° N: {n}", (10, -3)),
    (REAL, "Michibiki"): ("Michibiki, Japan,\nbut at 50°: {n}", (-9, 4)),
    (REAL, "Meridian"): ("Meridian, from\n40° N: {n}", (10, -3)),
    (REAL, "ASBM"): ("ASBM, real, from 65° N: {n}", (-1, -27)),
}
"""What stands beside a mark, and where, in points from it."""


def draw() -> Figure:
    """Draw satellites against the farthest distance, both on logarithmic axes."""
    apply_style()
    figure, axes = plt.subplots(figsize=(7.5, 6.2))
    shown = marks()
    for kind, look in LOOKS.items():
        of_kind = [mark for mark in shown if mark.kind == kind]
        axes.plot(
            [mark.farthest_km for mark in of_kind],
            [mark.num_sats for mark in of_kind],
            linestyle="none",
            label=kind,
            **look,
        )
    for mark in shown:
        if (mark.kind, mark.name) in LABELS:
            _write_beside(axes, mark)
    axes.text(
        0.02,
        0.03,
        "h: hours for one turn\nAfter the colon: satellites",
        transform=axes.transAxes,
        fontsize=SMALL_PT,
    )
    _scale(axes)
    figure.legend(*axes.get_legend_handles_labels(), loc="outside lower center", ncols=2, fontsize=SMALL_PT)
    title = figure_title(
        "fewer satellites, but farther away",
        {"region": REGION, "min. elevation": f"{MIN_ELEVATION_deg:g}°"},
    )
    figure.suptitle(title, fontsize=12, fontweight="bold")
    return figure


def _write_beside(axes: Axes, mark: Mark) -> None:
    text, (right_pt, up_pt) = LABELS[mark.kind, mark.name]
    side = "center" if right_pt == 0 else "left" if right_pt > 0 else "right"
    axes.annotate(
        text.format(n=mark.num_sats),
        (mark.farthest_km, mark.num_sats),
        xytext=(right_pt, up_pt),
        textcoords="offset points",
        ha=side,
        fontsize=SMALL_PT,
        color=LOOKS[mark.kind]["color"],
    )


def _scale(axes: Axes) -> None:
    """Set the axes, with the loss that belongs to each distance above."""
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set(xlim=(1000, 120_000), ylim=(1, 1000))
    distances_km = (1000, 2000, 5000, 10_000, 20_000, 50_000, 100_000)
    axes.set_xticks(distances_km, [f"{distance:,}" for distance in distances_km])
    numbers = (2, 3, 5, 10, 20, 50, 100, 200, 500)
    axes.set_yticks(numbers, [str(number) for number in numbers])
    axes.minorticks_off()
    axes.set_xlabel(axis_label("farthest distance to the serving satellite", "km"))
    axes.set_ylabel(axis_label("satellites", "number"))
    compared_km = low_orbit_cost(COMPARED_WITH_km).farthest_km
    above = axes.secondary_xaxis(
        "top",
        functions=(
            lambda distance_km: 20 * np.log10(np.maximum(distance_km, 1e-9) / compared_km),
            lambda loss_dB: compared_km * 10 ** (np.asarray(loss_dB) / 20),
        ),
    )
    above.set_xscale("linear")
    above.set_xticks((-5, 0, 5, 10, 15, 20, 25, 30))
    above.minorticks_off()
    above.set_xlabel("More Loss Than from 1000 km (dB)")


def make(output_dir: Path) -> list[Path]:
    """Write `regional_overview.png`."""
    figure = draw()
    path = save_figure(
        figure,
        output_dir / "regional_overview.png",
        command=figure_command("regional-overview"),
        config={
            "region": REGION,
            "min_elevation_deg": MIN_ELEVATION_deg,
            "marks": [mark._asdict() for mark in marks()],
        },
        notes="From stored results: data/regional_ellipses, data/regional_designs and data/real_regional. "
        "docs/regional.md explains them.",
    )
    plt.close(figure)
    return [path]

"""The figure style and its text helpers."""

import matplotlib as mpl
import pytest
from matplotlib import font_manager

from walkersim.plotting import style
from walkersim.plotting.sample import make_style_sample


@pytest.mark.parametrize(
    ("quantity", "unit", "label"),
    [
        ("orbit height", "km", "Orbit Height (km)"),
        ("target PFD", "dBW/m²/MHz", "Target PFD (dBW/m²/MHz)"),
        (r"minimum $\epsilon-x$", "deg", r"Minimum $\epsilon-x$ (deg)"),
        ("satellites per plane", None, "Satellites per Plane"),
    ],
)
def test_axis_label(quantity: str, unit: str | None, label: str) -> None:
    assert style.axis_label(quantity, unit) == label


def test_title_names_every_parameter_and_wraps() -> None:
    parameters = {
        "orbit height": "1000 km",
        "min. elevation": "20°",
        "beam utilization": "20 %",
        "users": "500",
    }
    assert style.figure_title("worst-user coverage", parameters) == (
        "Worst-User Coverage\n"
        "Orbit Height: 1000 km | Min. Elevation: 20° | Beam Utilization: 20 %\n"
        "Users: 500"
    )


def test_a_long_parameter_moves_the_next_one_to_a_new_line() -> None:
    parameters = {"orbit height": "1000 km", "inclination": "77.45454545454545°", "min. elevation": "20°"}
    assert style.figure_title("coverage", parameters).splitlines()[1:] == [
        "Orbit Height: 1000 km | Inclination: 77.45454545454545°",
        "Min. Elevation: 20°",
    ]


def test_the_font_is_the_first_installed_one_in_the_list() -> None:
    style.apply_style()
    font_file = font_manager.findfont(font_manager.FontProperties(), fallback_to_default=False)
    font = font_manager.get_font(font_file).family_name
    installed = font_manager.get_font_names()
    assert font == next(name for name in style.SERIF_FONTS if name in installed)


def test_matplotlib_ships_the_last_font_in_the_list() -> None:
    shipped = font_manager.findfont(style.SERIF_FONTS[-1], fallback_to_default=False)
    assert shipped.startswith(mpl.get_data_path())


def test_sample_follows_the_rules() -> None:
    axes, colorbar_axes = make_style_sample().axes
    assert axes.get_xlabel() == "Elevation Angle (deg)"
    assert axes.get_ylabel() == "Slant Range (km)"
    assert colorbar_axes.get_ylabel() == "Free-Space Path Loss (dB)"
    assert "Frequency: 12 GHz" in axes.get_title()
    assert axes.collections[0].get_cmap().name == "viridis"
    assert axes.title.get_fontname() in style.SERIF_FONTS

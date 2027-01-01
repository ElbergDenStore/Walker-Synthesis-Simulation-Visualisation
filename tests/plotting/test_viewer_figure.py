"""The picture that the 3D view writes: what its legend lists, and that the legend lies beside the globe."""

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest
from matplotlib import pyplot as plt
from matplotlib.colors import to_rgb

from tests.plotting.test_viewer import needs_opengl
from walkersim.config import SimulationConfig, load_preset
from walkersim.plotting import viewer
from walkersim.plotting.viewer_geometry import MOST_ORBITS
from walkersim.plotting.viewer_scene import ORBIT_COLOR, Camera, ViewOptions

__all__ = ["needs_opengl"]


@pytest.fixture
def legends(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The labels in the legend of each picture that the test draws."""
    seen = []
    draw = viewer.figure_around

    def remember(*arguments: object) -> plt.Figure:
        figure = draw(*arguments)
        figure.canvas.draw()
        legend = figure.axes[0].get_legend()
        seen.append([text.get_text() for text in legend.get_texts()])
        image = figure.axes[0].images[0].get_array()
        first_column = np.flatnonzero((image < 255).any(axis=(0, 2)))[0]
        globe_begins_px = figure.axes[0].get_window_extent().x0 + first_column / 1800 * figure.bbox.width
        seen[-1].append("beside" if legend.get_window_extent().x1 < globe_begins_px else "on the picture")
        return figure

    monkeypatch.setattr(viewer, "figure_around", remember)
    return seen


def with_planes(num_planes: int) -> SimulationConfig:
    config = load_preset("default_walker_delta")
    orbits = dataclasses.replace(config.constellation, num_planes=num_planes, sats_per_plane=2, phasing=1)
    return dataclasses.replace(config, constellation=orbits)


@pytest.mark.usefixtures("needs_opengl")
def test_the_legend_lists_what_the_picture_shows(tmp_path: Path, legends: list[list[str]]) -> None:
    """A close view of a gap listed orbits and satellites that were far outside of it."""
    config = load_preset("default_walker_delta")
    options = ViewOptions(users="covered", plain_words=True)
    close = Camera(latitude_deg=70, longitude_deg=0, distance_m=7_000e3)
    viewer.render_constellation(config, tmp_path / "near.png", command="x", options=options, camera=close)
    viewer.render_constellation(config, tmp_path / "far.png", command="x", options=options)
    near, far = legends
    assert "Orbit" not in near and "Satellite" not in near and "Covered" in near
    assert far == ["Orbit", "Satellite", "Footprint", "Covered", "beside"]


@pytest.mark.usefixtures("needs_opengl")
def test_hundreds_of_orbits_do_not_hide_the_earth(tmp_path: Path, legends: list[list[str]]) -> None:
    config, path = with_planes(240), tmp_path / "many.png"
    options = ViewOptions(users="covered", region=True, min_satellites_in_view=2, plain_words=True)
    viewer.render_constellation(config, path, command="x", options=options)
    assert legends[0][0] == f"Orbit ({MOST_ORBITS} of 240)" and legends[0][-1] == "beside"
    assert json.loads(path.with_suffix(".json").read_text())["config"]["num_orbits_drawn"] == MOST_ORBITS
    picture = plt.imread(path)[250:1180, 600:, :3]
    is_blue = (np.abs(picture - to_rgb(ORBIT_COLOR)) < 0.05).all(axis=-1)
    assert is_blue.mean() < 0.15

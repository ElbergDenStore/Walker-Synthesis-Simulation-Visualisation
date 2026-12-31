"""Ground stations and inter-satellite links in the 3D viewer, the maps and the titles."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from matplotlib import pyplot as plt

from tests.plotting.test_viewer import draw, needs_opengl  # noqa: F401 (a fixture)
from walkersim.backhaul import existing_links
from walkersim.config import SimulationConfig, load_config, load_preset
from walkersim.plotting import viewer
from walkersim.plotting.figures import run_maps
from walkersim.plotting.style import figure_title
from walkersim.plotting.viewer_scene import LINK_COLOR, ViewOptions
from walkersim.results import SavedRun
from walkersim.simulate import backhaul_from_config, simulate

EXAMPLE = load_config(Path(__file__).parents[2] / "configs/arctic_ground_stations.toml")
SMALL_RUN = replace(EXAMPLE, duration_s=300, users=replace(EXAMPLE.users, num_ues=30))
BENT_PIPE = replace(SMALL_RUN, backhaul=replace(EXAMPLE.backhaul, inter_satellite_links=None))


@pytest.mark.usefixtures("needs_opengl")
def test_the_viewer_draws_the_links_that_exist_at_the_shown_time() -> None:
    scene = draw(EXAMPLE, footprints=False)
    assert len(scene.plotter.actors["ground stations"].mapper.dataset.points) == 4
    nums_drawn = set()
    for time_s in (0.0, 600.0, 1500.0):
        scene.draw(time_s)
        links = existing_links(scene.motion.satellites(time_s), backhaul_from_config(EXAMPLE))
        assert scene.plotter.actors["links"].mapper.dataset.n_lines == len(links)
        nums_drawn.add(len(links))
    assert len(nums_drawn) > 1
    assert ("Link", LINK_COLOR, "line") in scene.legend_entries()
    scene.plotter.close()


@pytest.mark.usefixtures("needs_opengl")
def test_the_viewer_shows_unconnected_satellites_and_their_users() -> None:
    scene = draw(BENT_PIPE, footprints=False, users="covered")
    assert "links" not in scene.plotter.actors
    for name in ("satellites", "users"):
        (colors,) = scene.plotter.actors[name].mapper.dataset.point_data.values()
        assert len(np.unique(colors, axis=0)) == 2, name  # connected or not, covered or not
    scene.plotter.close()


def titles_of(config: SimulationConfig) -> list[str]:
    run = SavedRun(config, simulate(config), {})
    figure = run_maps.draw_min_satellites(run)
    text = figure.get_suptitle()
    num_legends = len(figure.legends)
    plt.close(figure)
    assert num_legends == (config.backhaul is not None)
    return [text, viewer._title(config, ViewOptions())]


def test_titles_name_the_backhaul_and_only_then() -> None:
    for title in titles_of(SMALL_RUN):
        assert title.endswith("\nBackhaul: 4 Ground Stations at 10°, Grid Links above 80 km")
    map_title, view_title = titles_of(BENT_PIPE)
    assert map_title.startswith("Minimum Connected Satellites in View")
    assert view_title.endswith("\nBackhaul: 4 Ground Stations at 10°")
    for title in titles_of(replace(load_preset("default_walker_delta"), link=None)):
        assert "Backhaul" not in title and "Connected" not in title


def test_a_long_backhaul_takes_two_lines() -> None:
    title = figure_title("subject", {"backhaul": "word " * 20, "time": "0 s"})
    assert title.splitlines()[1] == "Time: 0 s"
    assert len(title.splitlines()) == 4

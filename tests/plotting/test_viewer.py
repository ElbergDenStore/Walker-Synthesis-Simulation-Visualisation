"""The 3D viewer, drawn without a display.

Drawing needs OpenGL, in software if there is no graphics card. Where it is missing, VTK can end the whole
process instead of raising an error. One trial image in another process decides whether these tests run.
"""

import dataclasses
import functools
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from matplotlib import pyplot as plt
from matplotlib.colors import to_rgb

from tests.plotting.test_save import png_size_px
from tests.quick_presets import quick_preset
from walkersim.config import BackhaulConfig, GroundStationConfig, SimulationConfig, load_preset, save_config
from walkersim.plotting import viewer
from walkersim.plotting.viewer_scene import NOT_COVERED_COLOR, Camera, Scene, ViewOptions
from walkersim.users import Users

TRIAL_IMAGE = "import pyvista; pyvista.Plotter(off_screen=True).screenshot(return_img=True)"
SMALL_PX = (450, 300)


@functools.cache
def reason_not_to_draw() -> str | None:
    try:
        subprocess.run([sys.executable, "-c", TRIAL_IMAGE], capture_output=True, timeout=120, check=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        return f"off-screen OpenGL does not work here (libosmesa6 libegl1 libgl1 provide it): {error}"
    return None


@pytest.fixture
def needs_opengl() -> None:
    reason = reason_not_to_draw()
    if reason:
        pytest.skip(reason)


def draw(
    config: SimulationConfig, camera: Camera | None = None, placed_users: Users | None = None, **options
) -> Scene:
    """Return a small scene. `options` are the fields of `ViewOptions`."""
    return viewer.build_scene(
        config,
        ViewOptions(**options),
        camera or Camera.over_region(config),
        placed_users,
        off_screen=True,
        size_px=SMALL_PX,
    )


def image_of(scene: Scene) -> np.ndarray:
    """Return the pixels `[row, column, rgb]` and close the scene."""
    image = scene.plotter.screenshot(return_img=True).astype(int)
    scene.plotter.close()
    return image


@pytest.mark.usefixtures("needs_opengl")
@pytest.mark.parametrize("preset", ["default_walker_delta", "default_walker_star"])
def test_the_scene_holds_what_the_options_ask_for(preset: str) -> None:
    config = load_preset(preset)
    scene = draw(config, footprints=False)
    assert {"globe", "coastlines", "orbits", "satellites"} <= scene.plotter.actors.keys()
    assert not {"footprints", "users", "region", "flight directions"} & scene.plotter.actors.keys()
    satellites_m = scene.plotter.actors["satellites"].mapper.dataset.points
    np.testing.assert_allclose(np.linalg.norm(satellites_m, axis=1), 7_378_137.0, rtol=1e-6)
    assert len(satellites_m) == config.constellation.num_sats
    scene.plotter.close()

    scene = draw(config, footprints=True, users="covered", region=True, flight_directions=True)
    assert {"footprints", "users", "region", "flight directions"} <= scene.plotter.actors.keys()
    scene.plotter.close()


@pytest.mark.usefixtures("needs_opengl")
def test_command_writes_a_png_of_the_house_size_with_its_sidecar(tmp_path: Path) -> None:
    config_path, path = tmp_path / "star.toml", tmp_path / "star.png"
    save_config(quick_preset("default_walker_star"), config_path)
    argv = [str(config_path), "--pole", "--users", "visible_count", "--time-s", "60", "--output", str(path)]
    assert viewer.main(argv) == 0

    assert png_size_px(path) == (1800, 1200)
    globe_area = plt.imread(path)[400:1000, 600:1200, :3]
    assert globe_area.std() > 0.02  # neither blank nor one colour
    assert len(np.unique(globe_area.reshape(-1, 3), axis=0)) > 100

    sidecar = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert sidecar["command"].startswith("walkersim view ")
    assert "--pole" in sidecar["command"]
    assert sidecar["config"]["simulation"]["constellation"]["sats_per_plane"] == 16
    assert sidecar["config"]["view"]["time_s"] == 60
    assert sidecar["config"]["camera"]["latitude_deg"] == 90
    assert sidecar["seed"] is None


@pytest.mark.usefixtures("needs_opengl")
def test_the_camera_looks_at_its_place_with_north_up() -> None:
    # A single covered user under the camera appears in the middle; one further north appears above it.
    config = quick_preset("default_walker_star")
    camera = Camera(latitude_deg=60.0, longitude_deg=20.0)
    for latitude_deg, rows in ((60.0, slice(140, 160)), (75.0, slice(50, 130))):
        user = Users(np.array([latitude_deg]), np.array([20.0]))
        with_user = image_of(draw(config, camera, user, users="covered", footprints=False))
        without_user = image_of(draw(config, camera, footprints=False))
        changed_rows, changed_columns = np.nonzero(np.abs(with_user - without_user).sum(axis=-1) > 60)
        assert changed_rows.size > 0
        assert rows.start <= changed_rows.min() and changed_rows.max() < rows.stop
        assert abs(changed_columns.mean() - SMALL_PX[0] / 2) < 3


@pytest.mark.usefixtures("needs_opengl")
def test_both_frames_give_the_same_image_at_one_instant() -> None:
    config = quick_preset("default_walker_delta")
    earth_fixed = image_of(draw(config, time_s=600.0, frame="earth_fixed"))
    inertial = image_of(draw(config, time_s=600.0, frame="inertial"))
    # Rounding moves a few pixels along the edges of the lines.
    assert np.abs(earth_fixed - inertial).mean() < 0.5


@pytest.mark.usefixtures("needs_opengl")
def test_the_time_slider_moves_the_satellites() -> None:
    config = quick_preset("default_walker_delta")
    options = ViewOptions(users="visible_count")
    scene = draw(config, users="visible_count")
    viewer.add_window_controls(scene, config, options)
    before = scene.plotter.actors["satellites"].mapper.dataset.points.copy()

    (slider,) = scene.plotter.widgets.slider_widgets
    slider.GetRepresentation().SetValue(1500)
    slider.InvokeEvent("EndInteractionEvent")
    after = scene.plotter.actors["satellites"].mapper.dataset.points
    np.testing.assert_allclose(after, scene.motion.satellites(1500), rtol=1e-6, atol=1)
    assert np.linalg.norm(after - before, axis=1).min() > 1e6
    scene.plotter.close()


def test_without_a_display_the_window_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(viewer, "_has_display", lambda: False)
    with pytest.raises(RuntimeError, match="no display"):
        viewer.view_constellation(quick_preset("default_walker_delta"))


def test_mistakes_give_one_line(monkeypatch, capsys) -> None:
    monkeypatch.setattr(viewer, "_has_display", lambda: False)
    for name, message in (
        ("regional_delta", "describes a grid search: use walkersim synthesize grid"),
        ("missing.toml", "there is no file missing.toml"),
        ("default_walker_star", "there is no display to open a window on; add --output FILE.png"),
    ):
        assert viewer.main([name]) == 1
        printed = capsys.readouterr().err
        assert message in printed
        assert printed.count("\n") == 1


@pytest.mark.usefixtures("needs_opengl")
def test_the_legend_lists_only_what_is_drawn() -> None:
    config = quick_preset("default_walker_delta")
    options = ViewOptions(users="covered", footprints=False)

    def legend(config) -> list[str]:
        scene = viewer.build_scene(config, options, Camera.over_pole(), off_screen=True, size_px=(60, 40))
        labels = [label for label, _, _ in scene.legend_entries()]
        scene.plotter.close()
        return labels

    assert legend(config) == ["Orbit", "Satellite", "Covered"]
    sparse = dataclasses.replace(config.constellation, num_planes=1, sats_per_plane=1, phasing=0)
    assert legend(dataclasses.replace(config, constellation=sparse)) == ["Orbit", "Satellite", "Not Covered"]
    station = GroundStationConfig(name="Aalborg", latitude_deg=57, longitude_deg=10)
    bent_pipe = dataclasses.replace(config, backhaul=BackhaulConfig(ground_stations=(station,)))
    assert "Link" not in legend(bent_pipe)
    assert "Not Connected" in legend(bent_pipe)


def test_the_title_names_what_changes_the_image() -> None:
    delta = quick_preset("default_walker_delta")
    assert "Elevation" not in viewer._title(delta, ViewOptions(footprints=False))
    assert "Min. Elevation: 20°" in viewer._title(delta, ViewOptions(footprints=True))
    assert "12:01:30 UTC" in viewer._title(delta, ViewOptions(time_s=90))
    star = dataclasses.replace(quick_preset("default_walker_star"), latitude_range_deg=(10.0, 80.0))
    assert "Min. Latitude: 10°" in viewer._title(star, ViewOptions())
    seam_at_equator = dataclasses.replace(star.constellation, seam_latitude_deg=0.0)
    star = dataclasses.replace(star, constellation=seam_at_equator)
    assert "Seam Latitude: 0°" in viewer._title(star, ViewOptions())


@pytest.mark.usefixtures("needs_opengl")
def test_a_user_with_one_of_two_satellites_is_not_covered() -> None:
    config = quick_preset("default_walker_star")
    camera = Camera(latitude_deg=60.0, longitude_deg=20.0)
    around = Users(np.linspace(55, 83, 200), np.linspace(-180, 180, 200))
    scene = draw(config, camera, around, users="covered", min_satellites_in_view=2)
    num_visible = scene.visible_counts(np.array([0.0]))[:, 0]
    assert (num_visible == 1).any() and (num_visible >= 2).any()
    colors = scene.plotter.actors["users"].mapper.dataset["Data"]
    is_purple = np.isclose(colors, to_rgb(NOT_COVERED_COLOR), atol=0.01).all(axis=1)
    np.testing.assert_array_equal(is_purple, num_visible < 2)
    names = {name for name, _, _ in scene.legend_entries()}
    assert {"2 or More in View", "Fewer Than 2 in View"} <= names and "Covered" not in names
    scene.plotter.close()

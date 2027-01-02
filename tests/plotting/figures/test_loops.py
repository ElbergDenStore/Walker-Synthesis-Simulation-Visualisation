"""The moving pictures of the 101 show what the orbits do, and the website has today's version."""

import json
import re
import xml.etree.ElementTree as ElementTree
from importlib.resources import files
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, features

import walkersim
from walkersim.cli import main
from walkersim.constants import EARTH_RADIUS_EQUATOR_m
from walkersim.geometry.orbit_drift import geostationary_elevation_deg
from walkersim.plotting.figures import (
    apogee_stays,
    earth_turns,
    geostationary_view,
    north_lower,
    planes_drift,
)
from walkersim.plotting.figures.globe_frames import map_directions, turned_about_z

ON_THE_WEBSITE = Path(str(files(walkersim))) / "web/static/loops"
NUMBERS = {
    "earth-turns": earth_turns.numbers,
    "geostationary": geostationary_view.numbers,
    "planes-drift": planes_drift.numbers,
    "north-lower": north_lower.numbers,
    "apogee-stays": apogee_stays.numbers,
}
DRAWINGS = {
    "geostationary": geostationary_view.draw,
    "planes-drift": lambda: planes_drift.draw(is_moving=True),
    "planes-drift-still": lambda: planes_drift.draw(is_moving=False),
    "north-lower": lambda: north_lower.draw(is_moving=True),
    "north-lower-still": lambda: north_lower.draw(is_moving=False),
    "apogee-stays": lambda: apogee_stays.draw(is_moving=True),
    "apogee-stays-still": lambda: apogee_stays.draw(is_moving=False),
}
NUMBER = re.compile(r"-?\d+\.?\d*")
MOTIONS = "{http://www.w3.org/2000/svg}animate", "{http://www.w3.org/2000/svg}animateTransform"


# What the website shows


@pytest.mark.parametrize("name", NUMBERS)
def test_the_website_has_the_numbers_of_today(name: str) -> None:
    record = json.loads((ON_THE_WEBSITE / f"{name}.json").read_text(encoding="utf-8"))
    assert record["command"] == f"walkersim figure {name}"
    assert record["numbers"] == pytest.approx(NUMBERS[name](), rel=1e-9)


@pytest.mark.parametrize("name", DRAWINGS)
def test_the_website_has_the_drawings_of_today(name: str) -> None:
    """The same words and shapes. Coordinates may differ in their last decimal, by another rounding."""
    stored = (ON_THE_WEBSITE / f"{name}.svg").read_text(encoding="utf-8")
    drawn = DRAWINGS[name]()
    assert NUMBER.sub("#", stored) == NUMBER.sub("#", drawn), f"make it again: walkersim figure {name}"
    np.testing.assert_allclose(_numbers_in(stored), _numbers_in(drawn), atol=0.11)


def test_the_website_has_the_whole_loop_of_the_turning_earth() -> None:
    """Not compared pixel by pixel: another font or another version of the encoder gives other bytes."""
    if not features.check("avif"):
        pytest.skip("this Pillow cannot read AVIF")
    with Image.open(ON_THE_WEBSITE / "earth-turns.avif") as loop:
        assert loop.size == (800, 600)
        assert loop.n_frames == earth_turns.TURNS_PER_DAY * earth_turns.FRAMES_PER_TURN
        assert _duration_s(loop) == pytest.approx(earth_turns.numbers()["duration_s"])
    with Image.open(ON_THE_WEBSITE / "earth-turns-still.jpg") as still:
        assert still.size == (800, 600)


def test_a_phone_loads_all_loops_in_well_under_a_megabyte() -> None:
    assert sum(path.stat().st_size for path in ON_THE_WEBSITE.iterdir()) < 700_000


# The commands


def test_the_command_draws_the_turning_earth(tmp_path: Path) -> None:
    if not features.check("avif"):
        pytest.skip("this Pillow cannot write AVIF")
    assert main(["figure", "earth-turns", "--frames-per-turn", "1", "--output", str(tmp_path)]) == 0
    names = {path.name for path in tmp_path.iterdir()}
    assert names == {"earth-turns.avif", "earth-turns-still.jpg", "earth-turns.json"}
    with Image.open(tmp_path / "earth-turns.avif") as loop:
        assert (loop.n_frames, loop.size) == (earth_turns.TURNS_PER_DAY, (800, 600))
        assert _duration_s(loop) == pytest.approx(earth_turns.numbers()["duration_s"])
    record = json.loads((tmp_path / "earth-turns.json").read_text(encoding="utf-8"))
    assert record["command"] == "walkersim figure earth-turns --frames-per-turn 1"


@pytest.mark.parametrize("name", ["planes-drift", "north-lower", "apogee-stays"])
def test_the_command_draws_a_loop_and_its_still_picture(name: str, tmp_path: Path) -> None:
    assert main(["figure", name, "--output", str(tmp_path)]) == 0
    assert {path.name for path in tmp_path.iterdir()} == {f"{name}.svg", f"{name}-still.svg", f"{name}.json"}
    motions = _motions(tmp_path / f"{name}.svg")
    # All parts have the same length and start together, so the loop never falls apart.
    assert {motion.get("dur") for motion in motions} == {f"{NUMBERS[name]()['duration_s']:g}s"}
    assert _motions(tmp_path / f"{name}-still.svg") == []
    for motion in motions:
        shares = [float(share) for share in motion.get("keyTimes").split(";")]
        assert shares[0] == 0 and shares == sorted(shares) and shares[-1] <= 1
        assert len(shares) == len(motion.get("values").split(";"))


def test_the_command_draws_the_geostationary_satellite(tmp_path: Path) -> None:
    assert main(["figure", "geostationary", "--output", str(tmp_path)]) == 0
    drawing = (tmp_path / "geostationary.svg").read_text(encoding="utf-8")
    assert f"Denmark: {float(geostationary_elevation_deg(56)):.0f}° above the horizon" in drawing
    assert "Denmark: 26°" in drawing and "Svalbard: 3°" in drawing


# The turning Earth


@pytest.fixture(scope="module")
def one_day() -> np.ndarray:
    return earth_turns.satellite_positions(4800)


def test_the_satellite_ends_the_day_where_it_began(one_day: np.ndarray) -> None:
    """Within a degree: the last frame is followed by the first, 22 degrees further along the orbit."""
    assert _angle_deg(one_day[-1], one_day[0]) < 1


def test_the_satellite_stays_on_the_orbit_that_is_drawn(one_day: np.ndarray) -> None:
    """The orbit stands still in the picture, the Earth turns eastward: SGP4 agrees to a third of a degree."""
    angles_rad = earth_turns.earth_angles_rad(one_day)
    in_plane_axes = np.array(
        [turned_about_z(position, angle) for position, angle in zip(one_day, angles_rad, strict=True)]
    )
    inclination = np.radians(earth_turns.INCLINATION_deg)
    normal = np.array([0, -np.sin(inclination), np.cos(inclination)])
    radius = np.linalg.norm(in_plane_axes, axis=1)
    assert np.degrees(np.abs(in_plane_axes @ normal / radius)).max() < 0.33
    assert radius == pytest.approx(1 + earth_turns.orbit_height_m() / EARTH_RADIUS_EQUATOR_m, abs=0.003)


def test_each_ground_track_lies_24_degrees_west_of_the_last(one_day: np.ndarray) -> None:
    x, y, z = one_day.T
    northward = np.flatnonzero((z[:-1] < 0) & (z[1:] >= 0)) + 1
    crossings_deg = np.unwrap(np.degrees(np.arctan2(y, x))[northward], period=360)
    assert len(crossings_deg) >= earth_turns.TURNS_PER_DAY - 1
    assert np.diff(crossings_deg) == pytest.approx(-24, abs=0.4)
    assert earth_turns.numbers()["track_shift_west_deg_per_turn"] == pytest.approx(24, abs=1e-6)


def test_the_day_colours_a_band_around_the_globe_without_a_hole(one_day: np.ndarray) -> None:
    """Every longitude up to the edge of the band, and nothing beyond it."""
    is_coloured = np.isfinite(earth_turns.first_step_in_view(one_day[::5]))
    latitude_deg = np.abs(np.degrees(np.arcsin(map_directions()[:, 0, 2])))
    edge_deg = earth_turns.numbers()["highest_latitude_in_band_deg"]
    assert is_coloured[latitude_deg < edge_deg - 2].all()
    assert not is_coloured[latitude_deg > edge_deg + 0.5].any()


# The drawings


def test_planes_turn_clockwise_from_above_and_only_equal_ones_together() -> None:
    drawing = planes_drift.draw(is_moving=True)
    turns_deg = [float(value) for value in re.findall(r'type="rotate"[^>]*values="0;([-\d.]+);', drawing)]
    low, high = (
        planes_drift.drift_deg_per_day(orbit) for orbit in (planes_drift.ORBIT, planes_drift.OTHER_ORBIT)
    )
    assert low < high < 0  # both westward
    # In SVG clockwise is positive. Left the southern and northern halves of two equal planes, then right.
    first_deg, other_deg = (-rate * planes_drift.NUM_DAYS for rate in (low, high))
    assert turns_deg == pytest.approx([first_deg] * 4 + [first_deg, other_deg] * 2, rel=1e-4)
    assert planes_drift.angle_between_deg(planes_drift.NUM_DAYS) == pytest.approx(90, abs=1)


def test_the_apogee_wanders_at_45_degrees_and_stays_at_the_critical_inclination() -> None:
    whole_turn, half_turn = apogee_stays.days_shown(), apogee_stays.days_shown() / 2
    assert whole_turn / 365.25 == pytest.approx(4.0, abs=0.05)
    assert apogee_stays.apogee_latitude_deg(45, 0) == pytest.approx(45)
    assert apogee_stays.apogee_latitude_deg(45, half_turn) == pytest.approx(-45)
    assert apogee_stays.apogee_latitude_deg(45, whole_turn) == pytest.approx(45)
    critical_deg = apogee_stays.CRITICAL_INCLINATION_deg
    assert apogee_stays.apogee_latitude_deg(critical_deg, whole_turn) == pytest.approx(critical_deg)


def test_the_satellite_is_slow_at_the_apogee() -> None:
    """Of the twelve dots, one for each hour, most are in the half of the ellipse around the apogee."""
    hours = 2 * np.pi * np.arange(12) / 12
    anomaly = apogee_stays.eccentric_anomaly_rad(hours)
    assert anomaly - apogee_stays.ECCENTRICITY * np.sin(anomaly) == pytest.approx(hours)
    assert np.count_nonzero(np.cos(anomaly) < 0) == 9


def test_the_circle_left_alone_sinks_in_the_north_and_comes_back() -> None:
    """Its centre begins at the Earth's, is moved down (south) by twice the frozen shift, and returns. At
    `ENLARGED` times its size the shift must still leave the orbit outside the Earth."""
    frozen_km, whole_turn = north_lower.frozen_shift_km(), north_lower.days_shown()
    moved_km = [north_lower.shift_km(day) for day in (0, whole_turn / 4, whole_turn / 2, whole_turn)]
    assert moved_km == pytest.approx([0, frozen_km, 2 * frozen_km, 0], abs=1e-9)

    drawing = north_lower.draw(is_moving=True)
    (turning,) = re.findall(r'translate\(100 ([\d.]+)\)"><g [^>]*><circle cy="([-\d.]+)"', drawing)
    (turned_deg,) = re.findall(r'type="rotate"[^>]*values="0;([-\d.]+)"', drawing)
    turning_y, orbit_y = float(turning[0]), float(turning[1])
    earth_y = north_lower.LEFT_CENTER[1]
    assert float(turned_deg) == 360  # clockwise: above 63.4 degrees an ellipse turns against the flight
    assert turning_y + orbit_y == pytest.approx(earth_y, abs=0.01)
    shift_drawn_km = (turning_y - orbit_y - earth_y) / north_lower.UNITS_PER_m / north_lower.ENLARGED / 1e3
    assert shift_drawn_km == pytest.approx(2 * frozen_km, abs=0.02)
    assert north_lower.ORBIT_RADIUS - (turning_y - orbit_y - earth_y) > north_lower.EARTH_RADIUS
    assert "14 km lower" in north_lower.draw(is_moving=False)


def _numbers_in(drawing: str) -> list[float]:
    return [float(number) for number in NUMBER.findall(drawing)]


def _motions(path: Path) -> list[ElementTree.Element]:
    return [element for element in ElementTree.parse(path).iter() if element.tag in MOTIONS]


def _duration_s(loop: Image.Image) -> float:
    milliseconds = 0
    for frame in range(loop.n_frames):
        loop.seek(frame)
        loop.load()
        milliseconds += loop.info["duration"]
    return milliseconds / 1000


def _angle_deg(first: np.ndarray, second: np.ndarray) -> float:
    cos = first @ second / np.linalg.norm(first) / np.linalg.norm(second)
    return float(np.degrees(np.arccos(cos)))

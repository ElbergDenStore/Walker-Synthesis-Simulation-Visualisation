"""Draws the frames of the loop `earth-turns`: a globe, the ground a satellite has passed over, and its orbit.

Everything is given in the axes of the orbital plane: x to the place where the satellite crosses the equator
northward, z to the North Pole. In these axes the orbit stands still and the Earth turns about z. Lengths are
in Earth radii, and the Earth is a sphere, as its flattening could not be seen.
"""

from collections.abc import Sequence
from functools import cache

import numpy as np
from cartopy.io import shapereader
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

from walkersim.plotting.figures.loop_parts import BLUE, LAND, ORANGE, SEA, SKY, WHITE, YELLOW
from walkersim.plotting.style import resolved_font
from walkersim.plotting.viewer_globe import INCLUDED_MAP, MAP_FOLDER

FRAME_SIZE_PX = (800, 600)
SHARPENING = 2
"""Frames are drawn this many times larger and then made smaller, which smooths every edge."""
WIDTH_PX, HEIGHT_PX = (SHARPENING * size for size in FRAME_SIZE_PX)
EARTH_RADIUS_PX = 252 * SHARPENING
TEXT_SIZE_PX = 32 * SHARPENING
MARGIN_PX = 24 * SHARPENING

CAMERA_LATITUDE_DEG = 28.0
CAMERA_FROM_NODE_DEG = 48.0
"""How far east of the northward crossing the camera stands. From here the orbit is seen as an open curve, and
each new track is painted in the west and carried across the picture by the Earth."""

MAP_CELLS = (720, 1440)
"""Rows from north to south, columns from 180 degrees west: four cells to a degree."""

PASSED_OPACITY = 0.42
EDGE_BRIGHTNESS = 0.55
"""The globe gets darker towards its edge, so that it looks round."""


def map_directions() -> np.ndarray:
    """Return the direction of every cell of the map from the Earth's centre, `[row, column, xyz]`."""
    rows, columns = MAP_CELLS
    latitude = np.pi / 2 - (np.arange(rows) + 0.5) * np.pi / rows
    longitude = (np.arange(columns) + 0.5) * 2 * np.pi / columns - np.pi
    return directions(latitude[:, None], longitude[None, :])


def directions(latitude_rad: np.ndarray, longitude_rad: np.ndarray) -> np.ndarray:
    """Return unit vectors to places on the Earth, with xyz last."""
    x = np.cos(latitude_rad) * np.cos(longitude_rad)
    y = np.cos(latitude_rad) * np.sin(longitude_rad)
    return np.stack([x, y, np.broadcast_to(np.sin(latitude_rad), x.shape)], axis=-1)


def draw_frame(
    earth_angle_rad: float,
    passed: np.ndarray,
    tracks: Sequence[tuple[np.ndarray, float]],
    orbit: np.ndarray,
    satellite: np.ndarray,
    label: str,
) -> Image.Image:
    """Return one frame.

    `earth_angle_rad` is the angle of the Greenwich meridian from the x axis of the plane. `passed` says how
    strongly each cell of the map is coloured, 0 to 1. `tracks` are ground tracks, `[point, xyz]` in
    Earth-fixed axes, each with its opacity; `orbit` `[point, xyz]` and `satellite` `[xyz]` are in the axes of
    the plane.
    """
    image = Image.fromarray(_globe(earth_angle_rad, passed))
    for track, opacity in tracks:
        with_track = image.copy()
        _draw_line(ImageDraw.Draw(with_track), turned_about_z(track, earth_angle_rad), YELLOW, 3)
        image = Image.blend(image, with_track, opacity)
    draw = ImageDraw.Draw(image)
    _draw_line(draw, orbit, WHITE, 3)
    in_picture = _camera_axes() @ satellite
    if _is_visible(in_picture):
        (x, y), radius = _pixels(in_picture), 8 * SHARPENING
        box = (x - radius, y - radius, x + radius, y + radius)
        draw.ellipse(box, fill=ORANGE, outline=WHITE, width=2 * SHARPENING)
    _write(draw, label)
    return image.resize(FRAME_SIZE_PX, Image.Resampling.LANCZOS)


def _write(draw: ImageDraw.ImageDraw, label: str) -> None:
    """Write the time in the upper corner, and the names of the lines, in their colours, in the lower one."""
    font = ImageFont.truetype(font_manager.findfont(resolved_font()), TEXT_SIZE_PX)
    draw.text((MARGIN_PX, MARGIN_PX), label, WHITE, font, anchor="la")
    bottom = HEIGHT_PX - MARGIN_PX
    draw.text((MARGIN_PX, bottom - 1.25 * TEXT_SIZE_PX), "Orbit", WHITE, font, anchor="ls")
    draw.text((MARGIN_PX, bottom), "Ground track", YELLOW, font, anchor="ls")


@cache
def _camera_axes() -> np.ndarray:
    """Return the axes of the picture as rows: to the right, up, and towards the camera."""
    toward = directions(np.radians(CAMERA_LATITUDE_DEG), np.radians(CAMERA_FROM_NODE_DEG))
    right = np.cross([0, 0, 1], toward)
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(toward, right), toward])


@cache
def _ground_in_pixels() -> tuple[np.ndarray, np.ndarray]:
    """Return which pixels show the Earth, `[row, column]`, and the direction of the ground in each of these,
    `[pixel, xyz]`.

    The camera is so far away that all lines of sight are parallel.
    """
    x = (np.arange(WIDTH_PX) + 0.5 - WIDTH_PX / 2) / EARTH_RADIUS_PX
    y = (HEIGHT_PX / 2 - np.arange(HEIGHT_PX) - 0.5) / EARTH_RADIUS_PX
    x, y = np.meshgrid(x, y)
    is_earth = x**2 + y**2 <= 1
    x, y = x[is_earth], y[is_earth]
    return is_earth, np.stack([x, y, np.sqrt(1 - x**2 - y**2)], axis=-1) @ _camera_axes()


@cache
def _land_map() -> np.ndarray:
    """Return where there is land, 1 or 0, in the cells of the map."""
    rows, columns = MAP_CELLS
    image = Image.new("L", (columns, rows), 0)
    draw = ImageDraw.Draw(image)
    for shape in shapereader.Reader(MAP_FOLDER / f"ne_{INCLUDED_MAP}_land.shp").geometries():
        for polygon in getattr(shape, "geoms", [shape]):
            longitude_deg, latitude_deg = np.asarray(polygon.exterior.coords).T[:2]
            corners = zip(
                (longitude_deg + 180) * columns / 360, (90 - latitude_deg) * rows / 180, strict=True
            )
            draw.polygon(list(corners), fill=1)
    return np.asarray(image, dtype=float)


def _globe(earth_angle_rad: float, passed: np.ndarray) -> np.ndarray:
    """Return the sky and the globe as colours, `[row, column, RGB]`."""
    is_earth, ground = _ground_in_pixels()
    rows, columns = MAP_CELLS
    latitude = np.arcsin(np.clip(ground[:, 2], -1, 1))
    longitude = np.arctan2(ground[:, 1], ground[:, 0]) - earth_angle_rad
    row = np.clip(((np.pi / 2 - latitude) / np.pi * rows).astype(int), 0, rows - 1)
    column = np.floor((longitude + np.pi) / (2 * np.pi) * columns).astype(int) % columns

    colors = _mix(_rgb(SEA), _rgb(LAND), _land_map()[row, column])
    colors = _mix(colors, _rgb(BLUE), PASSED_OPACITY * passed[row, column])
    toward_camera = ground @ _camera_axes()[2]
    colors *= (EDGE_BRIGHTNESS + (1 - EDGE_BRIGHTNESS) * toward_camera)[:, None]
    picture = np.full((HEIGHT_PX, WIDTH_PX, 3), _rgb(SKY))
    picture[is_earth] = colors
    return picture.round().astype(np.uint8)


def _rgb(color: str) -> np.ndarray:
    return np.array([int(color[start : start + 2], 16) for start in (1, 3, 5)], dtype=float)


def _mix(color: np.ndarray, other: np.ndarray, share_of_other: np.ndarray) -> np.ndarray:
    return color + (other - color) * share_of_other[:, None]


def turned_about_z(positions: np.ndarray, angle_rad: float) -> np.ndarray:
    """Return positions, with xyz last, turned eastward about the Earth's axis."""
    x, y, z = np.moveaxis(positions, -1, 0)
    cos, sin = np.cos(angle_rad), np.sin(angle_rad)
    return np.stack([x * cos - y * sin, x * sin + y * cos, z], axis=-1)


def _draw_line(draw: ImageDraw.ImageDraw, line: np.ndarray, color: str, width_px: float) -> None:
    """Draw the parts of a line, `[point, xyz]`, that the Earth does not hide."""
    in_picture = line @ _camera_axes().T
    is_visible = _is_visible(in_picture)
    # Pieces begin and end where the line goes behind the Earth.
    ends = np.flatnonzero(np.diff(is_visible, prepend=False, append=False))
    for start, end in zip(ends[::2], ends[1::2], strict=True):
        points = [tuple(point) for point in _pixels(in_picture[start:end])]
        if len(points) > 1:
            draw.line(points, fill=color, width=round(width_px * SHARPENING), joint="curve")


def _is_visible(in_picture: np.ndarray) -> np.ndarray:
    """Return whether points are on the near side or beside the Earth."""
    return (in_picture[..., 2] > 0) | (np.hypot(in_picture[..., 0], in_picture[..., 1]) > 1)


def _pixels(in_picture: np.ndarray) -> np.ndarray:
    x = WIDTH_PX / 2 + EARTH_RADIUS_PX * in_picture[..., 0]
    y = HEIGHT_PX / 2 - EARTH_RADIUS_PX * in_picture[..., 1]
    return np.stack([x, y], axis=-1)

"""The 3D scene: a globe with the orbits, satellites, footprints and users of one simulation at one instant.
With a backhaul, also the ground stations and the inter-satellite links that exist at that instant.

`Scene.draw` places everything in Earth-fixed axes, in metres. It can be called again for another instant.
viewer.py turns a scene into an image or a window.
"""

from dataclasses import dataclass
from typing import Literal

import matplotlib as mpl
import numpy as np
import pyvista as pv
from matplotlib.colors import to_rgb

from walkersim.backhaul import existing_links, satellites_with_backhaul
from walkersim.config import SimulationConfig
from walkersim.coverage import simulate_service
from walkersim.geodesy import geodetic_to_ecef
from walkersim.plotting import plain_words
from walkersim.plotting.style import BLUE, COLORMAP, GREEN, ORANGE, PURPLE
from walkersim.plotting.viewer_geometry import (
    ConstellationMotion,
    footprint_outlines,
    latitude_circle,
    orbits_to_draw,
)
from walkersim.plotting.viewer_globe import INCLUDED_MAP, coastlines, globe_mesh, land_map
from walkersim.simulate import backhaul_from_config
from walkersim.users import Users

COAST_COLOR = "#8C8C8C"
ORBIT_COLOR = BLUE
SATELLITE_COLOR = "#002F5C"
NOT_CONNECTED_COLOR = "#A6A6A6"
GROUND_STATION_COLOR = "#000000"
LINK_COLOR = "#E69F00"
FOOTPRINT_COLOR = ORANGE
REGION_COLOR = "#222222"
COVERED_COLOR = GREEN
NOT_COVERED_COLOR = PURPLE

# Line widths and point sizes below are in pixels before anti-aliasing, which halves them (see build_scene).
FIELD_OF_VIEW_deg = 30.0
MARGIN_AROUND_ORBITS = 1.06
ARROW_LENGTH_m = 900e3
INSTANTS_FOR_COLOR_SCALE = 200


@dataclass(frozen=True, kw_only=True)
class ViewOptions:
    """What the scene shows besides the globe, the orbits and the satellites."""

    time_s: float = 0.0
    """The instant shown, in seconds since the start of the simulation."""
    footprints: bool = True
    """Outline where each satellite is at or above the minimum elevation."""
    users: Literal["none", "covered", "visible_count"] = "none"
    """Show the users, coloured by whether they are covered or by how many satellites they see."""
    min_satellites_in_view: int = 1
    """How many satellites a covered user sees at once, for `users="covered"`."""
    region: bool = False
    """Draw the two latitudes that limit the region of interest."""
    flight_directions: bool = False
    """Draw an arrow at each satellite. Shows the seam of a Walker Star, where the planes move oppositely."""
    frame: Literal["earth_fixed", "inertial"] = "earth_fixed"
    """What stands still when the time changes: the globe, or the orbital planes. The image at one instant is
    the same, because the camera is placed over a point on the Earth."""
    map_resolution: Literal["110m", "50m", "10m"] = INCLUDED_MAP
    """Natural Earth map. The finer ones, for a close view, are downloaded at first use."""
    mark_center: str = ""
    """Draw a ring around the middle of the picture and call it this in the legend, to show a small gap."""
    plain_words: bool = False
    """Write the title and the legend for people who do not work with satellites (plain_words.py)."""


@dataclass(frozen=True, kw_only=True)
class Camera:
    """A camera above a place on the Earth, looking straight down at it. North is up in the image.

    Over the North Pole, `longitude_deg` is the meridian that runs down from the centre of the image.
    """

    latitude_deg: float
    longitude_deg: float
    distance_m: float | None = None
    """Distance from the Earth's centre; None shows the orbits in full. A camera below the satellites, for
    example at 7000 km, shows the ground close up."""

    @classmethod
    def over_region(cls, config: SimulationConfig) -> "Camera":
        """Return a camera over the middle of the region of interest."""
        return cls(
            latitude_deg=sum(config.latitude_range_deg) / 2,
            longitude_deg=sum(config.users.longitude_range_deg) / 2,
        )

    @classmethod
    def over_pole(cls) -> "Camera":
        """Return a camera over the North Pole, where the planes of a Walker Star cross."""
        return cls(latitude_deg=90.0, longitude_deg=0.0)


class Scene:
    """Draws one simulation into a PyVista plotter."""

    def __init__(
        self, plotter: pv.Plotter, config: SimulationConfig, options: ViewOptions, users: Users | None
    ) -> None:
        """Draw the globe. `users` is needed if the options show users."""
        self.plotter = plotter
        self.motion = ConstellationMotion(config)
        self._config = config
        self._options = options
        self._users = users
        self._backhaul = backhaul_from_config(config)
        self._orbits_drawn = orbits_to_draw(config.constellation.num_planes)
        self._drawn: dict[str, bool] = {}
        """Whether the last `draw` showed such an object, by its name in the legend, if it can be absent."""
        self.max_visible_count = self._highest_visible_count() if options.users == "visible_count" else None

        plotter.set_background("white")
        # One lamp at the camera, so that the globe is shaded evenly towards its edge
        plotter.remove_all_lights()
        plotter.add_light(pv.Light(light_type="headlight"))
        plotter.add_mesh(
            globe_mesh(),
            texture=land_map(options.map_resolution),
            ambient=0.6,
            diffuse=0.4,
            smooth_shading=True,
            name="globe",
        )
        self._draw_lines("coastlines", coastlines(options.map_resolution), COAST_COLOR, width=3)
        if options.region:
            circles = [latitude_circle(latitude_deg) for latitude_deg in config.latitude_range_deg]
            self._draw_lines("region", circles, REGION_COLOR, width=6)
        if config.backhaul is not None:
            stations = config.backhaul.ground_stations
            stations_m = geodetic_to_ecef(
                [station.latitude_deg for station in stations],
                [station.longitude_deg for station in stations],
                [station.height_m for station in stations],
            )
            self._draw_points("ground stations", stations_m, size=40, color=GROUND_STATION_COLOR)

    @property
    def num_orbits_drawn(self) -> int:
        """How many orbits are drawn. A constellation with very many orbital planes has more."""
        return len(self._orbits_drawn)

    def draw(self, time_s: float) -> None:
        """Draw everything that moves, in place of what was drawn for another instant."""
        satellites_m = self.motion.satellites(time_s)
        orbits_m = self.motion.orbit_rings(time_s)[self._orbits_drawn]
        self._draw_lines("orbits", orbits_m, ORBIT_COLOR, width=7)
        if self._backhaul is None:
            self._draw_points("satellites", satellites_m, size=32, color=SATELLITE_COLOR)
        else:
            self._draw_backhaul(satellites_m)
        if self._options.footprints:
            outlines = footprint_outlines(satellites_m, self._config.min_elevation_deg)
            self._draw_lines("footprints", outlines, FOOTPRINT_COLOR, width=5)
        if self._options.flight_directions:
            self._draw_arrows(satellites_m, self.motion.flight_directions(time_s))
        if self._options.users != "none":
            self._draw_users(time_s)
        if self._options.frame == "inertial":
            self._turn_to_inertial_axes(time_s)

    def place_camera(self, camera: Camera, time_s: float) -> None:
        """Move the camera to its place over the Earth as the Earth is turned at `time_s`."""
        latitude_rad, longitude_rad = np.radians([camera.latitude_deg, camera.longitude_deg])
        upwards = np.array(
            [
                np.cos(latitude_rad) * np.cos(longitude_rad),
                np.cos(latitude_rad) * np.sin(longitude_rad),
                np.sin(latitude_rad),
            ]
        )
        northwards = np.array(
            [
                -np.sin(latitude_rad) * np.cos(longitude_rad),
                -np.sin(latitude_rad) * np.sin(longitude_rad),
                np.cos(latitude_rad),
            ]
        )
        ground_m = geodetic_to_ecef(camera.latitude_deg, camera.longitude_deg)
        distance_m = camera.distance_m or self._distance_showing_all_orbits_m()
        # Straight above the place on the ground, and looking straight down at it
        position_m = ground_m + (distance_m - np.linalg.norm(ground_m)) * upwards

        if self._options.frame == "inertial":
            ecef_to_inertial = self.motion.inertial_to_ecef(time_s).T
            position_m, ground_m, northwards = (
                ecef_to_inertial @ vector for vector in (position_m, ground_m, northwards)
            )
        self.plotter.camera.position = position_m
        self.plotter.camera.focal_point = ground_m
        self.plotter.camera.up = northwards
        self.plotter.camera.view_angle = FIELD_OF_VIEW_deg
        self.plotter.renderer.ResetCameraClippingRange()

    def legend_entries(self) -> list[tuple[str, str, Literal["line", "point", "arrow"]]]:
        """Return name, colour and shape of everything drawn last, except users coloured by a count."""
        entries = [("Orbit", ORBIT_COLOR, "line"), ("Satellite", SATELLITE_COLOR, "point")]
        if self._options.flight_directions:
            entries.append(("Flight Direction", ORBIT_COLOR, "arrow"))
        if self._options.footprints:
            entries.append(("Footprint", FOOTPRINT_COLOR, "line"))
        if self._options.region:
            entries.append(("Region Limit", REGION_COLOR, "line"))
        if self._options.users == "covered":
            entries.append(("Covered", COVERED_COLOR, "point"))
            entries.append(("Not Covered", NOT_COVERED_COLOR, "point"))
        if self._backhaul is not None:
            entries.append(("Not Connected", NOT_CONNECTED_COLOR, "point"))
            entries.append(("Ground Station", GROUND_STATION_COLOR, "point"))
            entries.append(("Link", LINK_COLOR, "line"))
        drawn = [entry for entry in entries if self._drawn.get(entry[0], True)]
        is_plain = self._options.plain_words
        names = plain_words.LEGEND if is_plain else {}
        names = names | plain_words.users_in_legend(self._options.min_satellites_in_view, is_plain)
        num_planes = self._config.constellation.num_planes
        if self.num_orbits_drawn < num_planes:
            names["Orbit"] = f"Orbit ({self.num_orbits_drawn} of {num_planes})"
        return [(names.get(label, label), color, shape) for label, color, shape in drawn]

    def visible_counts(self, times_s: np.ndarray) -> np.ndarray:
        """Return how many satellites that can serve each user sees, `[ue, time]`."""
        return simulate_service(
            self.motion.propagator,
            self._users.latitude_deg,
            self._users.longitude_deg,
            times_s,
            self._config.min_elevation_deg,
            backhaul=self._backhaul,
        ).num_visible

    def _highest_visible_count(self) -> int:
        """Return the end of the colour scale. It is the same for every instant, so images can be compared."""
        times_s = np.linspace(0, self._config.duration_s, INSTANTS_FOR_COLOR_SCALE)
        return int(self.visible_counts(np.append(times_s, self._options.time_s)).max())

    def _distance_showing_all_orbits_m(self) -> float:
        half_view_rad = np.radians(FIELD_OF_VIEW_deg / 2)
        return MARGIN_AROUND_ORBITS * self.motion.orbit_radius_m / np.sin(half_view_rad)

    def _draw_backhaul(self, satellites_m: np.ndarray) -> None:
        """Draw the links, and the satellites in two colours: connected to a ground station or not."""
        is_connected = satellites_with_backhaul(satellites_m, self._backhaul)
        colors = np.where(is_connected[:, np.newaxis], to_rgb(SATELLITE_COLOR), to_rgb(NOT_CONNECTED_COLOR))
        self._draw_points("satellites", satellites_m, size=32, scalars=colors, rgb=True)
        links = existing_links(satellites_m, self._backhaul)
        self._drawn |= {
            "Satellite": is_connected.any(),
            "Not Connected": not is_connected.all(),
            "Link": len(links) > 0,
        }
        if len(links) > 0:
            self._draw_lines("links", satellites_m[links], LINK_COLOR, width=6)
        else:
            self.plotter.remove_actor("links")

    def _draw_users(self, time_s: float) -> None:
        positions_m = geodetic_to_ecef(self._users.latitude_deg, self._users.longitude_deg)
        num_visible = self.visible_counts(np.array([time_s]))[:, 0]
        if self._options.users == "covered":
            is_covered = num_visible >= self._options.min_satellites_in_view
            self._drawn |= {"Covered": is_covered.any(), "Not Covered": not is_covered.all()}
            colors = np.where(is_covered[:, np.newaxis], to_rgb(COVERED_COLOR), to_rgb(NOT_COVERED_COLOR))
        else:
            colors = visible_count_colormap(self.max_visible_count)(num_visible)[:, :3]
        self._draw_points("users", positions_m, size=26, scalars=colors, rgb=True)

    def _draw_points(self, name: str, positions_m: np.ndarray, size: float, **appearance) -> None:
        self.plotter.add_mesh(
            pv.PolyData(positions_m),
            name=name,
            point_size=size,
            render_points_as_spheres=True,  # round instead of square
            lighting=False,
            reset_camera=False,
            **appearance,
        )

    def _draw_lines(
        self, name: str, lines_m: list[np.ndarray] | np.ndarray, color: str, width: float
    ) -> None:
        """Draw lines of positions `[point, xyz]` as one object."""
        # VTK takes all points in one list, and per line the number of points followed by their indices.
        first_points = np.cumsum([0] + [len(line) for line in lines_m[:-1]])
        connections = [
            np.r_[len(line), np.arange(first, first + len(line))]
            for line, first in zip(lines_m, first_points, strict=True)
        ]
        mesh = pv.PolyData(np.concatenate(lines_m), lines=np.concatenate(connections))
        self.plotter.add_mesh(
            mesh, name=name, color=color, line_width=width, lighting=False, reset_camera=False
        )

    def _draw_arrows(self, satellites_m: np.ndarray, directions: np.ndarray) -> None:
        points = pv.PolyData(satellites_m)
        points["direction"] = directions
        arrow = pv.Arrow(tip_length=0.4, tip_radius=0.14, shaft_radius=0.045)
        arrows = points.glyph(orient="direction", scale=False, factor=ARROW_LENGTH_m, geom=arrow)
        self.plotter.add_mesh(
            arrows, name="flight directions", color=ORBIT_COLOR, lighting=False, reset_camera=False
        )

    def _turn_to_inertial_axes(self, time_s: float) -> None:
        ecef_to_inertial = np.eye(4)
        ecef_to_inertial[:3, :3] = self.motion.inertial_to_ecef(time_s).T
        for actor in self.plotter.actors.values():
            if isinstance(actor, pv.Actor):
                actor.user_matrix = ecef_to_inertial


def visible_count_colormap(max_visible_count: int) -> mpl.colors.Colormap:
    """Return one colour per count, from 0 to the highest."""
    return mpl.colormaps[COLORMAP].resampled(max_visible_count + 1)

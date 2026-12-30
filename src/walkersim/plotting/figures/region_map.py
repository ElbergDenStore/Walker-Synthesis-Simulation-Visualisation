"""Map of the region that the constellations must cover (paper Fig. 6).

The coastlines are Natural Earth's. Cartopy downloads them the first time and keeps them in its data folder,
so later runs need no network.
"""

from pathlib import Path

import cartopy.crs as ccrs
import numpy as np
from cartopy.io import shapereader
from cartopy.mpl.geoaxes import GeoAxes
from matplotlib import path as mpath
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from walkersim.config import load_preset
from walkersim.plotting.figures.output import figure_command
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, figure_title

# Longitudes of the paper's region, 73°10' W to 33°30' E. The latitudes are in the preset regional_delta.
LONGITUDE_RANGE_DEG = (-(73 + 10 / 60), 33.5)

COASTLINE_SCALE = "50m"  # 1 : 50 million
LAND_COLOR = "#BFBFBF"
COAST_COLOR = "#666666"
POINTS_PER_SIDE = 100

# Where the map is true to scale: MATLAB's default for this projection, which gave the paper's map its shape.
STANDARD_PARALLELS_DEG = (15.0, 75.0)
PARALLELS_DEG = (60, 75)
# The side of its label that touches each meridian. The outer labels start beside the curved frame.
MERIDIAN_LABEL_SIDES = {-60: "right", -30: "center", 0: "center", 30: "left"}


def region_outline(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float]
) -> tuple[np.ndarray, np.ndarray]:
    """Return longitudes and latitudes around the region, anticlockwise from the south-west corner.

    Points lie close together along all four sides, because parallels are curved on the map.
    """
    south, north = latitude_range_deg
    west, east = longitude_range_deg
    eastward = np.linspace(west, east, POINTS_PER_SIDE)
    northward = np.linspace(south, north, POINTS_PER_SIDE)
    longitude_deg = np.concatenate(
        [eastward, np.full(POINTS_PER_SIDE, east), eastward[::-1], np.full(POINTS_PER_SIDE, west)]
    )
    latitude_deg = np.concatenate(
        [np.full(POINTS_PER_SIDE, south), northward, np.full(POINTS_PER_SIDE, north), northward[::-1]]
    )
    return longitude_deg, latitude_deg


def map_projection(
    latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float]
) -> ccrs.LambertConformal:
    """Return the paper's Lambert conformal conic projection, centred on the region."""
    return ccrs.LambertConformal(
        central_longitude=sum(longitude_range_deg) / 2,
        central_latitude=sum(latitude_range_deg) / 2,
        standard_parallels=STANDARD_PARALLELS_DEG,
    )


def land_file() -> Path:
    """Return the shapefile with the land areas, after downloading it if this machine does not have it."""
    return Path(shapereader.natural_earth(COASTLINE_SCALE, "physical", "land"))


def draw(latitude_range_deg: tuple[float, float], longitude_range_deg: tuple[float, float]) -> Figure:
    """Draw the land inside the region, framed by its outline."""
    plate = ccrs.PlateCarree()
    projection = map_projection(latitude_range_deg, longitude_range_deg)
    longitude_deg, latitude_deg = region_outline(latitude_range_deg, longitude_range_deg)
    outline = mpath.Path(projection.transform_points(plate, longitude_deg, latitude_deg)[:, :2])

    apply_style()
    figure, axes = plt.subplots(subplot_kw={"projection": projection})
    axes.set_xlim(outline.vertices[:, 0].min(), outline.vertices[:, 0].max())
    axes.set_ylim(outline.vertices[:, 1].min(), outline.vertices[:, 1].max())
    axes.set_boundary(outline)

    land = shapereader.Reader(land_file()).geometries()
    axes.add_geometries(land, plate, facecolor=LAND_COLOR, edgecolor=COAST_COLOR, linewidth=0.5)
    axes.gridlines(
        xlocs=list(MERIDIAN_LABEL_SIDES), ylocs=PARALLELS_DEG, linestyle=":", color="black", linewidth=0.7
    )
    _label_grid(axes, latitude_range_deg[0], longitude_range_deg[0])
    parameters = {
        "latitude": " to ".join(_degrees_and_minutes(limit, "N", "S") for limit in latitude_range_deg),
        "longitude": " to ".join(_degrees_and_minutes(limit, "E", "W") for limit in longitude_range_deg),
    }
    axes.set_title(figure_title("region of interest", parameters))
    return figure


def make(output_dir: Path) -> list[Path]:
    """Write `roi.png`."""
    region = {
        "latitude_range_deg": load_preset("regional_delta").latitude_range_deg,
        "longitude_range_deg": LONGITUDE_RANGE_DEG,
    }
    path = save_figure(
        draw(**region),
        output_dir / "roi.png",
        command=figure_command("region-map"),
        config=region | {"coastlines": f"Natural Earth land, 1:{COASTLINE_SCALE}"},
    )
    return [path]


def _label_grid(axes: GeoAxes, south_deg: float, west_deg: float) -> None:
    """Write the latitudes along the west side of the region and the longitudes along the south side."""
    plate = ccrs.PlateCarree()
    for latitude_deg in PARALLELS_DEG:
        axes.annotate(
            f"{latitude_deg}° N",
            (west_deg, latitude_deg),
            xycoords=plate,
            xytext=(-6, 0),
            textcoords="offset points",
            ha="right",
            va="center",
        )
    for longitude_deg, side in MERIDIAN_LABEL_SIDES.items():
        hemisphere = " W" if longitude_deg < 0 else " E" if longitude_deg > 0 else ""
        axes.annotate(
            f"{abs(longitude_deg)}°{hemisphere}",
            (longitude_deg, south_deg),
            xycoords=plate,
            xytext=(0, -6),
            textcoords="offset points",
            ha=side,
            va="top",
        )


def _degrees_and_minutes(angle_deg: float, positive: str, negative: str) -> str:
    """Return for example "54°35' N"."""
    degrees, minutes = divmod(round(abs(angle_deg) * 60), 60)
    return f"{degrees}°{minutes:02d}' {positive if angle_deg >= 0 else negative}"

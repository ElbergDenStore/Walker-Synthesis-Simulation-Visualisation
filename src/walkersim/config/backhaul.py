"""Configuration of the backhaul: how a satellite must reach the ground network before it can serve users.

What is configured is what is required, so there is no separate switch that could contradict it:

- `users_only`: no backhaul is configured. Every satellite can serve at any time.
- `ground_station_in_view`: only ground stations are. A satellite can serve while a ground station sees it, as
  one that relays signals straight down again must (a bent pipe).
- `ground_station_through_links`: inter-satellite links are as well. A satellite can serve while links connect
  it to one that a ground station sees.
"""

from dataclasses import dataclass
from typing import Annotated, Literal

from walkersim.config.checks import check, check_choices, check_positive
from walkersim.config.plausible import Between, check_ranges

ServiceRequirement = Literal["users_only", "ground_station_in_view", "ground_station_through_links"]
LinkTopology = Literal["grid", "grid_and_seam", "all_in_view"]


@dataclass(frozen=True, kw_only=True)
class GroundStationConfig:
    """A station that connects satellites to the ground network."""

    name: str
    latitude_deg: float
    longitude_deg: float
    height_m: Annotated[float, Between("-500 m", "9 000 m")] = 0.0
    """Above the WGS84 ellipsoid."""
    min_elevation_deg: float = 10.0
    """The station reaches a satellite only at or above this elevation. It is lower than what users need,
    because a station has a large antenna that turns and a free horizon."""

    def __post_init__(self) -> None:
        check_ranges(self)
        check(self, "latitude_deg", -90 <= self.latitude_deg <= 90, "a latitude")
        check(self, "longitude_deg", -180 <= self.longitude_deg <= 180, "a longitude from -180 to 180")
        check(self, "min_elevation_deg", 0 <= self.min_elevation_deg < 90, "an angle from 0 to below 90")


@dataclass(frozen=True, kw_only=True)
class InterSatelliteLinkConfig:
    """Optical links between satellites. A link exists at each moment at which the limits below allow it."""

    topology: LinkTopology = "grid"
    """Which satellites may link (`walkersim.backhaul.possible_links`). `grid`: each one with its two
    neighbours in the plane and one in each neighbouring plane, but not across the seam of a Walker Star.
    `grid_and_seam`: also any two satellites across that seam. `all_in_view`: any two satellites."""
    min_grazing_altitude_m: Annotated[float, Between("1 km", "50 000 km", or_zero=True)] = 80e3
    """The lowest point of the line of sight over the WGS84 ellipsoid. Lower, the atmosphere disturbs it.
    It must be below the orbit; 0 lets only the Earth itself block a link."""
    max_range_m: Annotated[float | None, Between("100 km", "200 000 km")] = None
    """Longest link; None for no limit."""
    max_num_hops: int | None = None
    """Most links between the satellite that serves the user and the one a ground station sees; None for no
    limit."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_ranges(self)
        if self.max_num_hops is not None:
            check_positive(self, "max_num_hops")


@dataclass(frozen=True, kw_only=True)
class BackhaulConfig:
    """The ground stations and, optionally, the links between satellites."""

    ground_stations: tuple[GroundStationConfig, ...]
    inter_satellite_links: InterSatelliteLinkConfig | None = None

    def __post_init__(self) -> None:
        check(self, "ground_stations", len(self.ground_stations) > 0, "at least one ground station")


def service_requirement(backhaul: BackhaulConfig | None) -> ServiceRequirement:
    """Return the name of what a satellite needs to serve a user, besides being high enough."""
    if backhaul is None:
        return "users_only"
    if backhaul.inter_satellite_links is None:
        return "ground_station_in_view"
    return "ground_station_through_links"


def describe_backhaul(backhaul: BackhaulConfig) -> str:
    """Return every setting that changes a result, for titles and logs.

    For example "4 Ground Stations at 10°, Grid Links above 80 km".
    """
    stations = backhaul.ground_stations
    limits_deg = sorted({station.min_elevation_deg for station in stations})
    text = f"{len(stations)} Ground Station{'s' if len(stations) > 1 else ''} at "
    text += " to ".join(f"{limit_deg:g}°" for limit_deg in dict.fromkeys([limits_deg[0], limits_deg[-1]]))
    links = backhaul.inter_satellite_links
    if links is None:
        return text
    topology = {"grid": "Grid", "grid_and_seam": "Grid and Seam", "all_in_view": "All"}[links.topology]
    text += f", {topology} Links above {links.min_grazing_altitude_m / 1e3:g} km"
    if links.max_range_m is not None:
        text += f", up to {links.max_range_m / 1e3:g} km Long"
    if links.max_num_hops is not None:
        text += f", at Most {links.max_num_hops} Hop{'s' if links.max_num_hops > 1 else ''}"
    return text

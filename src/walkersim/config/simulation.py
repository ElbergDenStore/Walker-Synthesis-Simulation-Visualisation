"""Configuration of one simulation: a constellation, the users it serves and, optionally, the downlink.

These classes hold what a person chooses. MATLAB's `Cfg` also stores values computed from the choices. They
are not here, so that they cannot disagree with the choices:

- number of satellites: `ConstellationConfig.num_sats`
- stop time: start time plus duration
- user positions and their number: `walkersim.users`
- transmit gain (unless given), maximum transmit power and EIRP, beam grid: `walkersim.link`
- plane spacing (seam ratio) of a Walker Star: the walker elements, from `min_elevation_deg` and the
  lower limit of `latitude_range_deg`
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from walkersim.config.checks import (
    check,
    check_choices,
    check_longitudes,
    check_positive,
    check_region,
    check_utc,
)

ConstellationKind = Literal["delta", "star"]
Propagator = Literal["kepler", "sgp4"]
Frame = Literal["toolbox", "gmst"]


@dataclass(frozen=True, kw_only=True)
class ConstellationConfig:
    """A Walker constellation of circular orbits.

    A `delta` spreads its planes evenly over 360 degrees. A `star` spreads them over about 180 degrees, with
    a narrower gap at the seam where the planes move in opposite directions.
    """

    kind: ConstellationKind
    orbit_height_m: float
    """Height above the equatorial radius, 6378.137 km."""
    inclination_deg: float
    num_planes: int
    sats_per_plane: int
    phasing: float = 0.0
    """Walker phasing factor F of a delta: a whole number from 0 to num_planes - 1. Not used for a star,
    whose neighbouring planes are always shifted by half a satellite spacing; MATLAB stores num_planes / 2."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_positive(self, "orbit_height_m", "num_planes", "sats_per_plane")
        check(self, "inclination_deg", 0 <= self.inclination_deg <= 180, "an angle from 0 to 180")
        if self.kind == "delta":
            is_valid = self.phasing == int(self.phasing) and 0 <= self.phasing < self.num_planes
            check(self, "phasing", is_valid, f"a whole number from 0 to {self.num_planes - 1}")

    @property
    def num_sats(self) -> int:
        """Satellites in the whole constellation."""
        return self.num_planes * self.sats_per_plane


@dataclass(frozen=True, kw_only=True)
class UserConfig:
    """Where the users (UEs) are, within the simulation's latitude range and this longitude range."""

    kind: Literal["equal_area", "random", "population"]
    """`equal_area`: a regular grid with the same area per user. `random`: uniformly random points.
    `population`: random points weighted by population."""
    longitude_range_deg: tuple[float, float]
    num_ues: int | None = None
    """Number of users, for `equal_area` and `random`."""
    people_per_ue: float | None = None
    """One user stands for this many people, for `population`."""
    population_file: str | None = None
    """WorldPop GeoTIFF, for `population`."""
    seed: int = 0
    """Seed of the random draw, for `random` and `population`."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_longitudes(self)
        needed = ("people_per_ue", "population_file") if self.kind == "population" else ("num_ues",)
        for field in needed:
            check(self, field, getattr(self, field) is not None, f"a value, because kind is {self.kind!r}")
        check_positive(self, needed[0])


@dataclass(frozen=True, kw_only=True)
class BeamConfig:
    """The spot beams of one satellite."""

    layout: Literal["hexagonal", "oneweb"]
    """`hexagonal`: a flat array whose beams tile the whole footprint. `oneweb`: the 16 fan beams of a OneWeb
    satellite, which have a fixed orbit height, gain and PFD."""
    frequency_reuse_factor: int
    """Number of channels the band is split into for neighbouring beams; 1 means every beam uses the same."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_positive(self, "frequency_reuse_factor")


@dataclass(frozen=True, kw_only=True)
class LinkConfig:
    """The downlink from the satellites to the users."""

    frequency_Hz: float
    bandwidth_Hz: float
    target_PFD_dBW_m2_MHz: float
    """Power flux density that every beam centre produces on the ground."""
    rx_gain_dBi: float
    noise_figure_dB: float
    rx_steering_loss: bool
    """True if the user has a flat array facing the zenith, which loses gain away from it."""
    resource_utilisation: float
    """Share of the time and band, from 0 to 1, in which the interfering beams transmit."""
    share_bandwidth: bool
    """Whether users in the same beam of the same satellite split its bandwidth."""
    use_modified_shannon: bool
    """True: 0.56 log2(1 + SINR / 2 dB), an achievable throughput. False: the Shannon limit."""
    use_P618: bool
    """True: atmospheric loss and sky temperature from an ITU-R P.618 table. False: the fixed loss below."""
    fixed_atmospheric_loss_dB: float
    beams: BeamConfig
    P618_table_file: str | None = None
    """P.618 table; without it, the table nearest in frequency."""
    tx_gain_dBi: float | None = None
    """Transmit gain; without it, the gain that keeps the beam size on the ground the same at every height."""
    ignore_interference: bool = False

    def __post_init__(self) -> None:
        check_positive(self, "frequency_Hz", "bandwidth_Hz")
        check(self, "resource_utilisation", 0 <= self.resource_utilisation <= 1, "a share from 0 to 1")


@dataclass(frozen=True, kw_only=True)
class SimulationConfig:
    """One simulation. Without `link`, only the coverage is computed."""

    start_time_utc: datetime
    duration_s: float
    """The time steps are 0, sample_time_s, 2 sample_time_s, ... up to and including duration_s."""
    sample_time_s: float
    min_elevation_deg: float
    """A satellite serves a user only at or above this elevation."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north. The lower limit also sets the plane spacing of a Walker Star."""
    constellation: ConstellationConfig
    users: UserConfig
    link: LinkConfig | None = None
    propagator: Propagator = "kepler"
    frame: Frame = "toolbox"
    """Conversion from inertial to Earth-fixed positions: `toolbox` as MATLAB's satellite toolbox does it,
    `gmst` as the simpler fast_walker_ecef.m does it."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_utc(self, "start_time_utc")
        check(self, "duration_s", self.duration_s >= 0, "a value of 0 or more")
        check_positive(self, "sample_time_s")
        check_region(self)

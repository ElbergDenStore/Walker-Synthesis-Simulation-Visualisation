"""Configuration of one simulation: a constellation, the users it serves and, optionally, the downlink.

These classes hold what a person chooses. MATLAB's `Cfg` also stores values computed from the choices. They
are not here, so that they cannot disagree with the choices:

- number of satellites: `ConstellationConfig.num_sats`
- stop time: start time plus duration
- user positions and their number: `walkersim.users`
- transmit gain (unless given), maximum transmit power and EIRP, beam grid: `walkersim.link`
- plane spacing of a Walker Star, unless given: `walkersim.synthesis.plane_spacing`, from `min_elevation_deg`
  and the lowest latitude to cover
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from walkersim.config.backhaul import BackhaulConfig
from walkersim.config.checks import (
    check,
    check_choices,
    check_latitudes,
    check_longitudes,
    check_positive,
    check_region,
    check_utc,
)
from walkersim.link.frequency_reuse import cluster_steps

ConstellationKind = Literal["delta", "star"]
PropagatorName = Literal["kepler", "sgp4"]
EarthFrameName = Literal["equator_of_date", "iau_2006"]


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
    seam_latitude_deg: float | None = None
    """Latitude at which the coverage of a star must close across its seam, which sets the plane spacing.
    Without it, the latitude nearest the equator in the simulation's `latitude_range_deg`. Not used for a
    delta."""
    seam_ratio: float | None = None
    """Plane spacing of a star at its seam divided by the spacing between the other planes, for a
    constellation whose spacing is known; Iridium has 22 / 31.6. Without it, the ratio that its design gives
    for the seam latitude. Not used for a delta."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_positive(self, "orbit_height_m", "num_planes", "sats_per_plane")
        check(self, "inclination_deg", 0 <= self.inclination_deg <= 180, "an angle from 0 to 180")
        if self.seam_latitude_deg is not None:
            check(self, "seam_latitude_deg", -90 <= self.seam_latitude_deg <= 90, "a latitude")
        if self.seam_ratio is not None:
            check(self, "seam_ratio", self.seam_ratio >= 0, "a value of 0 or more")
            check(self, "seam_latitude_deg", self.seam_latitude_deg is None, "none, as seam_ratio is given")
        if self.kind == "delta":
            is_valid = self.phasing == int(self.phasing) and 0 <= self.phasing < self.num_planes
            check(self, "phasing", is_valid, f"a whole number from 0 to {self.num_planes - 1}")

    @property
    def num_sats(self) -> int:
        """Satellites in the whole constellation."""
        return self.num_planes * self.sats_per_plane


@dataclass(frozen=True, kw_only=True)
class ExcludedBox:
    """A part of the region without users, limited by two latitudes and two longitudes."""

    latitude_range_deg: tuple[float, float]
    longitude_range_deg: tuple[float, float]

    def __post_init__(self) -> None:
        check_latitudes(self)
        check_longitudes(self)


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
    excluded_boxes: tuple[ExcludedBox, ...] = ()
    """Parts of the region without users. For `population`, nobody lives there. For the other kinds, the
    users who would stand there are left out, so there are fewer than `num_ues`."""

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
    """Number of equal channels into which the band is divided, one per beam. Beams that are close to each
    other get different ones; 1 means that every beam uses the whole band. A hexagonal grid allows 1, 3, 4, 7,
    9, 12, 13 and so on (`walkersim.link.frequency_reuse`)."""

    def __post_init__(self) -> None:
        check_choices(self)
        is_possible = cluster_steps(self.frequency_reuse_factor) is not None
        check(self, "frequency_reuse_factor", is_possible, "a number i² + ij + j²: 1, 3, 4, 7, 9, 12, ...")


@dataclass(frozen=True, kw_only=True)
class LinkConfig:
    """The downlink from the satellites to the users."""

    frequency_Hz: float
    bandwidth_Hz: float
    """The band allocated to the system. A beam uses one channel of it, see `beam_bandwidth_Hz`."""
    target_PFD_dBW_m2_MHz: float
    """Power flux density that every beam centre produces on the ground."""
    rx_gain_dBi: float
    noise_figure_dB: float
    rx_steering_loss: bool
    """True: the user has a flat array facing the zenith, which loses gain away from it. False: a dish that
    turns towards the satellite."""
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
    """P.618 table, relative to the folder the program runs in. Without it, the one table in the repository's
    `data/p618/` that was made for `frequency_Hz`, to within 1 %."""
    tx_gain_dBi: float | None = None
    """Transmit gain; without it, the gain that keeps the beam size on the ground the same at every height."""
    interference: Literal["all_satellites", "serving_satellite", "none"] = "all_satellites"
    """Which beams on the user's channel disturb it: those of every satellite above its horizon, only those of
    the satellite that serves it, or none."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_positive(self, "frequency_Hz", "bandwidth_Hz")
        check(self, "resource_utilisation", 0 <= self.resource_utilisation <= 1, "a share from 0 to 1")

    @property
    def beam_bandwidth_Hz(self) -> float:
        """Bandwidth of one channel, which is what one beam transmits."""
        return self.bandwidth_Hz / self.beams.frequency_reuse_factor


@dataclass(frozen=True, kw_only=True)
class SimulationConfig:
    """One simulation. Without `link`, only the coverage is computed."""

    start_time_utc: datetime
    duration_s: float
    """The time steps are 0, sample_time_s, 2 sample_time_s, ... up to duration_s. The stop time is a step
    only if it falls on this grid, so that every step stands for the same time; see `include_stop_time`."""
    sample_time_s: float
    min_elevation_deg: float
    """A satellite serves a user only at or above this elevation."""
    latitude_range_deg: tuple[float, float]
    """Region to cover, south to north. Its latitude nearest the equator also sets the plane spacing of a
    Walker Star, unless the constellation has its own `seam_latitude_deg` or `seam_ratio`."""
    constellation: ConstellationConfig
    users: UserConfig
    link: LinkConfig | None = None
    backhaul: BackhaulConfig | None = None
    """How a satellite must reach the ground network to serve users. Without it, every satellite serves."""
    propagator: PropagatorName = "kepler"
    earth_frame: EarthFrameName = "equator_of_date"
    """The axes in which the orbits are given: `equator_of_date`, the Earth's own equator and axis at the
    start time, or `iau_2006`, axes fixed to the stars, in which the Earth's axis has moved by 0.14 degrees
    since the year 2000 (`EARTH_FRAMES` in `walkersim.propagation`)."""
    include_stop_time: bool = False
    """True: a stop time that is not on the time grid is added as one last, shorter step, as MATLAB's toolbox
    does it."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_utc(self, "start_time_utc")
        check(self, "duration_s", self.duration_s >= 0, "a value of 0 or more")
        check_positive(self, "sample_time_s")
        check_region(self)

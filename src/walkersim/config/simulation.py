"""Configuration of one simulation: a constellation, the users it serves and, optionally, the downlink.

These classes hold what a person chooses. Values that follow from the choices are not here, so that they
cannot disagree with them:

- number of satellites: `ConstellationConfig.num_sats`
- stop time: start time plus duration
- user positions and their number: `walkersim.users`
- transmit gain (unless given), maximum transmit power and EIRP, beam grid: `walkersim.link`
- plane spacing of a Walker Star, unless given: `walkersim.geometry.plane_spacing`, from `min_elevation_deg`
  and the lowest latitude to cover
"""

from dataclasses import dataclass, fields
from datetime import datetime
from typing import Annotated, Literal

from walkersim.config.backhaul import BackhaulConfig
from walkersim.config.checks import (
    check,
    check_choices,
    check_inclination_is_in_degrees,
    check_latitudes,
    check_links_are_below_orbit,
    check_longitudes,
    check_positive,
    check_region,
    check_utc,
)
from walkersim.config.plausible import ORBIT_HEIGHT, Between, check_ranges
from walkersim.geometry.frequency_reuse import cluster_steps
from walkersim.users import DISTRIBUTIONS

ConstellationKind = Literal["delta", "star"]
PropagatorName = Literal["kepler", "sgp4"]
EarthFrameName = Literal["equator_of_date", "iau_2006"]
RxAntennaName = Literal["flat_array", "dish"]


@dataclass(frozen=True, kw_only=True)
class ConstellationConfig:
    """A Walker constellation of circular orbits.

    A `delta` spreads its planes evenly over 360 degrees. A `star` spreads them over about 180 degrees, with
    a narrower gap at the seam where the planes move in opposite directions.
    """

    kind: ConstellationKind
    orbit_height_m: Annotated[float, ORBIT_HEIGHT]
    """Height above the equatorial radius, 6378.137 km."""
    inclination_deg: Annotated[float, Between("0 degrees", "180 degrees")]
    num_planes: int
    sats_per_plane: int
    phasing: float | None = None
    """Walker phasing factor F of a delta: a whole number from 0 to num_planes - 1. A star has none to choose:
    its neighbouring planes are always shifted by half a satellite spacing."""
    seam_latitude_deg: float | None = None
    """Latitude at which the coverage of a star must close across its seam, which sets the plane spacing.
    Without it, the latitude nearest the equator in the simulation's `latitude_range_deg`. A delta
    has no seam."""
    seam_ratio: float | None = None
    """Plane spacing of a star at its seam divided by the spacing between the other planes, for a
    constellation whose spacing is known; Iridium has 22 / 31.6. Without it, the ratio that its design gives
    for the seam latitude."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_ranges(self)
        check_positive(self, "num_planes", "sats_per_plane")
        if self.seam_latitude_deg is not None:
            check(self, "seam_latitude_deg", -90 <= self.seam_latitude_deg <= 90, "a latitude")
        if self.seam_ratio is not None:
            check(self, "seam_ratio", self.seam_ratio >= 0, "a value of 0 or more")
            check(self, "seam_latitude_deg", self.seam_latitude_deg is None, "none, as seam_ratio is given")
        if self.kind == "delta":
            is_valid = self.phasing in range(self.num_planes)
            check(self, "phasing", is_valid, f"a whole number from 0 to {self.num_planes - 1} for a delta")
            for field in ("seam_latitude_deg", "seam_ratio"):
                check(self, field, getattr(self, field) is None, "none, because only a star has a seam")
        else:
            expected = "none: the planes of a star are always shifted by half a satellite spacing"
            check(self, "phasing", self.phasing is None, expected)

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

    kind: str
    """The name of a distribution in `walkersim.users.DISTRIBUTIONS`, such as `equal_area` or `random`. Its
    function there says where it puts users, and its `settings` which of the following it needs. The others
    must be left out."""
    longitude_range_deg: tuple[float, float]
    num_ues: int | None = None
    """Number of users."""
    people_per_ue: float | None = None
    """One user stands for this many people."""
    population_file: str | None = None
    """WorldPop GeoTIFF."""
    seed: int = 0
    """Seed of the random draw. It changes nothing for a distribution that draws nothing."""
    excluded_boxes: tuple[ExcludedBox, ...] = ()
    """Parts of the region without users. For `population`, nobody lives there. For the other kinds, the
    users who would stand there are left out, so there are fewer than `num_ues`."""

    def __post_init__(self) -> None:
        known = ", ".join(map(repr, DISTRIBUTIONS))
        check(self, "kind", self.kind in DISTRIBUTIONS, f"one of {known}")
        check_longitudes(self)
        needed = DISTRIBUTIONS[self.kind].settings
        for field in needed:
            check(self, field, getattr(self, field) is not None, f"a value, because kind is {self.kind!r}")
        optional = [field.name for field in fields(self) if field.default is None]
        for field in optional:
            is_valid = field in needed or getattr(self, field) is None
            check(self, field, is_valid, f"none, because kind {self.kind!r} does not use it")
        check_positive(self, *({"num_ues", "people_per_ue"} & set(needed)))

    @property
    def seed_used(self) -> int | None:
        """The seed, or None if nothing is drawn at random."""
        return self.seed if DISTRIBUTIONS[self.kind].is_random else None


@dataclass(frozen=True, kw_only=True)
class BeamConfig:
    """The spot beams of one satellite."""

    layout: Literal["hexagonal", "oneweb"]
    """`hexagonal`: a flat array whose beams tile the whole footprint. `oneweb`: the 16 fan beams of a OneWeb
    satellite, which have a fixed orbit height, gain and PFD."""
    frequency_reuse_factor: int
    """Number of equal channels into which the band is divided, one per beam. Beams that are close to each
    other get different ones; 1 means that every beam uses the whole band. A hexagonal grid allows 1, 3, 4, 7,
    9, 12, 13 and so on (`walkersim.geometry.frequency_reuse`)."""

    def __post_init__(self) -> None:
        check_choices(self)
        is_possible = cluster_steps(self.frequency_reuse_factor) is not None
        check(self, "frequency_reuse_factor", is_possible, "a number i² + ij + j²: 1, 3, 4, 7, 9, 12, ...")


@dataclass(frozen=True, kw_only=True)
class LinkConfig:
    """The downlink from the satellites to the users."""

    frequency_Hz: Annotated[float, Between("30 MHz", "300 GHz")]
    """The ionosphere can reflect lower frequencies, and the millimetre waves end at the higher one."""
    bandwidth_Hz: Annotated[float, Between("1 kHz", "20 GHz")]
    """The band allocated to the system. A beam uses one channel of it, see `beam_bandwidth_Hz`."""
    target_PFD_dBW_m2_MHz: Annotated[float, Between("-200 dBW/m²/MHz", "-50 dBW/m²/MHz")]
    """Power flux density that every beam centre produces on the ground."""
    rx_gain_dBi: Annotated[float, Between("-20 dBi", "90 dBi")]
    """0 radiates evenly in all directions; a dish of 70 m has 86 at 32 GHz."""
    noise_figure_dB: Annotated[float, Between("0 dB", "30 dB")]
    rx_antenna: RxAntennaName
    """The user's antenna. `flat_array`: lies on the ground, faces the zenith and steers its beam
    electronically, so it loses gain away from the zenith. `dish`: turns towards the satellite. The kind of
    antenna also decides how well it suppresses the other satellites in the sky."""
    resource_utilisation: float
    """Share of the time and band, from 0 to 1, in which the interfering beams transmit."""
    share_bandwidth: bool
    """Whether users in the same beam of the same satellite split its bandwidth."""
    use_modified_shannon: bool
    """True: 0.56 log2(1 + SINR / 2 dB), an achievable throughput. False: the Shannon limit."""
    use_P618: bool
    """True: atmospheric loss and sky temperature from an ITU-R P.618 table. False: the fixed loss below."""
    fixed_atmospheric_loss_dB: Annotated[float, Between("0 dB", "200 dB")]
    beams: BeamConfig
    P618_table_file: str | None = None
    """P.618 table, relative to the folder the program runs in. Without it, the one table in the repository's
    `data/p618/` that was made for `frequency_Hz`, to within 1 %."""
    tx_gain_dBi: Annotated[float | None, Between("-10 dBi", "80 dBi")] = None
    """Transmit gain; without it, the gain that keeps the beam size on the ground the same at every height."""
    interference: Literal["all_satellites", "serving_satellite", "none"] = "all_satellites"
    """Which beams on the user's channel disturb it: those of every satellite above its horizon, only those of
    the satellite that serves it, or none."""

    def __post_init__(self) -> None:
        check_choices(self)
        check_ranges(self)
        check(self, "bandwidth_Hz", self.bandwidth_Hz < self.frequency_Hz, "less than frequency_Hz")
        check(self, "resource_utilisation", 0 <= self.resource_utilisation <= 1, "a share from 0 to 1")

    @property
    def beam_bandwidth_Hz(self) -> float:
        """Bandwidth of one channel, which is what one beam transmits."""
        return self.bandwidth_Hz / self.beams.frequency_reuse_factor


@dataclass(frozen=True, kw_only=True)
class SimulationConfig:
    """One simulation. Without `link`, only the coverage is computed."""

    start_time_utc: datetime
    duration_s: Annotated[float, Between("0 s", "3 660 days")]
    """The time steps are 0, sample_time_s, 2 sample_time_s, ... up to duration_s. The stop time is a step
    only if it falls on this grid, so that every step stands for the same time."""
    sample_time_s: Annotated[float, Between("1 ms", "1 days")]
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

    def __post_init__(self) -> None:
        check_choices(self)
        check_utc(self, "start_time_utc")
        check_ranges(self)
        check_region(self)
        orbit = self.constellation
        check_inclination_is_in_degrees(self, orbit.inclination_deg, orbit.orbit_height_m)
        check_links_are_below_orbit(self.backhaul, orbit.orbit_height_m)

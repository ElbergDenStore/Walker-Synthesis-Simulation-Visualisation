"""What the title of a figure of a simulation run says about the run."""

from walkersim.config import LinkConfig, SimulationConfig
from walkersim.config.backhaul import describe_backhaul
from walkersim.plotting.stated_design import full_angle, latitude_text
from walkersim.results import SavedRun
from walkersim.users import DISTRIBUTIONS


def constellation_name(config: SimulationConfig) -> str:
    """Return for example "Walker Delta 4×14, Phasing 2" (planes × satellites per plane)."""
    constellation = config.constellation
    name = f"Walker {constellation.kind.title()} {constellation.num_planes}×{constellation.sats_per_plane}"
    if constellation.kind == "delta":
        name += f", Phasing {constellation.phasing:g}"
    return name


def geometry_parameters(config: SimulationConfig) -> dict[str, str]:
    """Return the settings that change where the satellites are and which of them a user sees."""
    parameters = {
        "orbit height": f"{config.constellation.orbit_height_m / 1e3:g} km",
        "inclination": f"{full_angle(config.constellation.inclination_deg)}°",
        "min. elevation": f"{config.min_elevation_deg:g}°",
        "duration": duration_text(config.duration_s),
    }
    if config.constellation.kind == "star" and config.constellation.seam_latitude_deg is not None:
        parameters["seam latitude"] = latitude_text(config.constellation.seam_latitude_deg)
    if config.backhaul is not None:
        parameters["backhaul"] = describe_backhaul(config.backhaul)
    return parameters


def satellites_in_view(config: SimulationConfig) -> str:
    """Return what the counts of visible satellites count: only those that can serve."""
    return "satellites in view" if config.backhaul is None else "connected satellites in view"


def region_parameters(config: SimulationConfig) -> dict[str, str]:
    """Return the latitudes of the users, for a figure that is not a map."""
    south_deg, north_deg = config.latitude_range_deg
    return {"latitude": f"{latitude_text(south_deg)} to {latitude_text(north_deg)}"}


def link_parameters(run: SavedRun) -> dict[str, str]:
    """Return the main settings of the downlink. How many users share a beam depends on their number."""
    link = run.config.link
    parameters = {
        "downlink": f"{link.frequency_Hz / 1e9:g} GHz, {bandwidth_text(link.bandwidth_Hz)}",
        "reuse": f"{link.beams.frequency_reuse_factor}",
        "receiver": rx_antenna_text(link).replace("Flat Array", "Array"),  # or the line is too long
        "users": users_text(run),
    }
    if link.beams.layout == "hexagonal":  # OneWeb beams have a PFD of their own
        parameters["PFD"] = f"{link.target_PFD_dBW_m2_MHz:g} dBW/m²/MHz"
    if link.interference != "all_satellites":
        parameters["interference"] = link.interference.replace("_", " ")
    return parameters


def rx_antenna_text(link: LinkConfig) -> str:
    """Return the user's antenna, for example "33 dBi Flat Array"."""
    return f"{link.rx_gain_dBi:g} dBi {link.rx_antenna.replace('_', ' ').title()}"


def users_text(run: SavedRun) -> str:
    """Return the number of users and how they are spread, for example "2000 Equal-Area"."""
    return f"{len(run.result.users)} {DISTRIBUTIONS[run.config.users.kind].label}"


def bandwidth_text(bandwidth_Hz: float) -> str:
    """Return the bandwidth in MHz, or in kHz below 1 MHz."""
    return f"{bandwidth_Hz / 1e6:.4g} MHz" if bandwidth_Hz >= 1e6 else f"{bandwidth_Hz / 1e3:.4g} kHz"


def duration_text(duration_s: float) -> str:
    """Return the duration in hours, or in minutes below one hour, to three digits."""
    return f"{duration_s / 3600:.3g} h" if duration_s >= 3600 else f"{duration_s / 60:.3g} min"

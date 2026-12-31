"""The presets hold the same values as the configurations stored in the MATLAB export.

Each comparison lists every field of the MATLAB struct: its value according to the port's configuration, or
its name among the fields the port computes later or has dropped. A field that is in neither list fails the
test. Values must be equal to the last bit.
"""

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tests.reference.matlab_inputs import default_config
from walkersim.config import (
    ConstellationConfig,
    DetailedStageConfig,
    SimulationConfig,
    SynthesisConfig,
    UserConfig,
    load_config,
    load_preset,
)

REPOSITORY_ROOT = Path(__file__).parents[2]
LoadReference = Callable[[str], SimpleNamespace]

# Computed in MATLAB from the other fields; the port computes them in walkersim.users and walkersim.link.
COMPUTED_FIELDS = {"Flat_UE_array"}
COMPUTED_LINK_FIELDS = {"G_tx", "Max_P_tx_dBm", "Max_EIRP_dBm", "Max_EIRP_dBm_Hz", "BeamGrid"}

# Direction and Tx_type are only printed on a figure. Orbit_height_km is left over from the 1030 km design.
DROPPED_FIELDS = {"Orbit_height_km"}
DROPPED_LINK_FIELDS = {"Direction", "Tx_type"}

# How MATLAB's gridsearch runs and where it writes, not what it searches for.
DROPPED_SYNTHESIS_FIELDS = {"Max_workers", "Worker_stall_timeout_s", "folder_prefix"}


def matlab_fields(config: SimulationConfig) -> dict[str, object]:
    """Return the fields of MATLAB's Cfg that a simulation without link has."""
    constellation = config.constellation
    return {
        "WalkerStar": constellation.kind == "star",
        "Orbit_height": constellation.orbit_height_m,
        "Inclination": constellation.inclination_deg,
        "Num_planes": constellation.num_planes,
        "Sats_per_plane": constellation.sats_per_plane,
        "Phasing": constellation.phasing,
        "Total_sats": constellation.num_sats,
        "Min_elevation_UE": config.min_elevation_deg,
        "SampleTime": config.sample_time_s,
        "Lat_range_deg": config.latitude_range_deg,
        "StartTime": config.start_time_utc.timestamp(),
        "StopTime": (config.start_time_utc + timedelta(seconds=config.duration_s)).timestamp(),
    }


def matlab_link_fields(config: SimulationConfig) -> tuple[dict[str, object], dict[str, object]]:
    """Return the fields that a link budget adds to Cfg, and those of Cfg.DL."""
    link = config.link
    fields = {
        "FRF": link.beams.frequency_reuse_factor,
        "RU": link.resource_utilisation,
        "Use_P618": link.use_P618,
        "Modified_shannon": link.use_modified_shannon,
        "Simple_Atmospheric_Loss_dB": link.fixed_atmospheric_loss_dB,
        "Share_bandwidth": link.share_bandwidth,
        "Target_PFD_MHz": link.target_PFD_dBW_m2_MHz,
        "NumUEs": config.users.num_ues,
    }
    downlink_fields = {
        "f": link.frequency_Hz,
        "B": link.bandwidth_Hz,
        "NF": link.noise_figure_dB,
        "G_rx": link.rx_gain_dBi,
        "Rx_type": {"flat_array": "array", "dish": "none"}[link.rx_antenna],
    }
    return fields, downlink_fields


def assert_same_fields(stored: SimpleNamespace, expected: dict[str, object], not_compared: set[str]) -> None:
    unaccounted = vars(stored).keys() - expected.keys() - not_compared
    assert not unaccounted
    if expected.get("WalkerStar"):
        # MATLAB stores a phasing for a star, but places its planes without it. Here a star has none.
        expected = {name: value for name, value in expected.items() if name != "Phasing"}
    for name, value in expected.items():
        np.testing.assert_array_equal(getattr(stored, name), value, err_msg=name)


def assert_same_users(stored: SimpleNamespace, config: SimulationConfig) -> None:
    """Compare the number of stored user positions and the box they fill."""
    lats, lons = stored.Flat_UE_array.Lats, stored.Flat_UE_array.Lons
    assert config.users.kind == "equal_area"
    assert len(lats) == config.users.num_ues
    np.testing.assert_allclose((lats.min(), lats.max()), config.latitude_range_deg, rtol=0, atol=1e-12)
    np.testing.assert_allclose((lons.min(), lons.max()), config.users.longitude_range_deg, rtol=0, atol=1e-12)


def assert_same_link_simulation(
    stored: SimpleNamespace, config: SimulationConfig, absent_in_matlab: tuple[str, ...] = ()
) -> None:
    fields, downlink_fields = matlab_link_fields(config)
    expected = {**matlab_fields(config), **fields}
    for name in absent_in_matlab:
        assert not hasattr(stored, name)
        del expected[name]
    assert_same_fields(stored, expected, {"DL"} | COMPUTED_FIELDS | DROPPED_FIELDS)
    assert_same_fields(stored.DL, downlink_fields, COMPUTED_LINK_FIELDS | DROPPED_LINK_FIELDS)
    assert_same_users(stored, config)
    assert stored.DL.BeamGrid.OneWeb == (config.link.beams.layout == "oneweb")


@pytest.mark.parametrize("band", ["ku", "ka", "fr1"])
@pytest.mark.parametrize("kind", ["delta", "star"])
def test_default_config(matlab_reference: LoadReference, kind: str, band: str) -> None:
    run = getattr(matlab_reference("simulator_link"), f"default_walker{kind}_{band}_fast")
    assert_same_link_simulation(run.Cfg, default_config(kind, band))


@pytest.mark.parametrize("backend", ["toolbox", "fast"])
def test_example_simulation(matlab_reference: LoadReference, backend: str) -> None:
    """The MATLAB example never stores its latitude range in Cfg, although it places its users with it.

    Its Walker Star therefore got the plane spacing for latitude 0. `assert_same_users` checks the range.
    """
    config = load_config(REPOSITORY_ROOT / "configs" / "walker_star_ku_example.toml")
    stored = getattr(matlab_reference("simulator_link"), f"example_star_{backend}").Cfg
    assert_same_link_simulation(stored, config, absent_in_matlab=("Lat_range_deg",))


@pytest.mark.parametrize("backend", ["toolbox", "fast"])
@pytest.mark.parametrize("hours", [3, 24])
@pytest.mark.parametrize("kind", ["delta", "star"])
def test_coverage_simulation_can_be_expressed(
    matlab_reference: LoadReference, kind: str, hours: int, backend: str
) -> None:
    """These runs have no preset: the export script made up their configuration."""
    designs = {
        "delta": ConstellationConfig(
            kind="delta", orbit_height_m=1e6, inclination_deg=75, num_planes=4, sats_per_plane=13, phasing=2
        ),
        "star": ConstellationConfig(
            kind="star", orbit_height_m=510e3, inclination_deg=90, num_planes=7, sats_per_plane=22
        ),
    }
    default = load_preset("default_walker_delta")
    config = SimulationConfig(
        start_time_utc=default.start_time_utc,
        duration_s=hours * 3600,
        sample_time_s=60,
        min_elevation_deg=20,
        latitude_range_deg=default.latitude_range_deg,
        constellation=designs[kind],
        users=UserConfig(kind="equal_area", longitude_range_deg=(-180, 180), num_ues=200),
    )
    stored = getattr(matlab_reference("simulator_geometry"), f"{kind}_{hours}h_{backend}").Cfg
    assert_same_fields(stored, matlab_fields(config), COMPUTED_FIELDS)
    assert_same_users(stored, config)


@pytest.mark.parametrize(("preset", "variable"), [("regional_delta", "delta"), ("star", "star")])
def test_synthesis_preset(matlab_reference: LoadReference, preset: str, variable: str) -> None:
    config = load_preset(preset)
    assert isinstance(config, SynthesisConfig)
    stored = getattr(matlab_reference("gridsearch_ladder"), variable).Master_config
    expected = {
        "WalkerStar": config.kind == "star",
        "Lat_range_deg": config.latitude_range_deg,
        "Min_elevation_UE": config.min_elevation_deg,
        "Num_Planes": np.arange(config.num_planes_range[0], config.num_planes_range[1] + 1),
        "Sats_Plane": np.arange(config.sats_per_plane_range[0], config.sats_per_plane_range[1] + 1),
        "Inc_vec": config.inclination_deg.values(),
        "Target_num_candidates": config.target_num_candidates,
        "SampleTime": config.sample_time_s,
    }
    stage_names = ("Ultrafast", "Fast", "Detailed")
    assert_same_fields(stored, expected, set(stage_names) | DROPPED_SYNTHESIS_FIELDS)
    for name, stage in zip(stage_names, config.stages(), strict=True):
        stage_fields = {"Num_UEs": stage.num_ues, "Duration_h": stage.duration_s / 3600}
        assert_same_fields(getattr(stored, name), stage_fields, set())


def test_detailed_stage_with_half_the_uncovered_area(matlab_reference: LoadReference) -> None:
    """An older sweep, stored in the repository, used the sample count that global_delta uses."""
    stored = matlab_reference("existing_results").population_delta_lowlat.Master_config.Detailed
    detailed = DetailedStageConfig(
        certainty=0.99, uncovered_area_fraction=0.0005, uncovered_time_fraction=0.001
    )
    assert detailed == load_preset("global_delta").detailed
    assert detailed.samples_per_axis() == stored.Num_UEs

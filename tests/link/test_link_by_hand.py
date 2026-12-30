"""One link followed from the transmitter to the throughput, against numbers worked out by hand."""

from dataclasses import replace

import numpy as np
import pytest

from walkersim.config import ConstellationConfig, SimulationConfig, UserConfig, default_simulation_config
from walkersim.geodesy import ecef_to_geodetic
from walkersim.link.beams import BeamGrid
from walkersim.link.pfd import EIRP_density_for_PFD_dBm_Hz, max_tx_power_dBm
from walkersim.link.setup import LinkSetup
from walkersim.simulate import propagator_from_config, simulate


def overhead_config() -> SimulationConfig:
    """Return one satellite at 1000 km, on the equator, and one user straight below it."""
    default = default_simulation_config()
    config = replace(
        default,
        duration_s=0,
        latitude_range_deg=(0, 0),
        earth_frame="sidereal_rotation",  # keeps the orbit in the plane of today's equator
        constellation=ConstellationConfig(
            kind="delta", orbit_height_m=1e6, inclination_deg=0, num_planes=1, sats_per_plane=1
        ),
        link=replace(
            default.link,
            frequency_Hz=10e9,
            bandwidth_Hz=30e6,
            target_PFD_dBW_m2_MHz=-120,
            rx_gain_dBi=30,
            noise_figure_dB=10 * np.log10(2),
            use_modified_shannon=False,
            fixed_atmospheric_loss_dB=1,
        ),
    )
    _, longitude_deg, _ = ecef_to_geodetic(propagator_from_config(config).positions_ecef([0.0])[0, 0])
    # A random place in a region without extent is that place.
    below = UserConfig(kind="random", num_ues=1, longitude_range_deg=(float(longitude_deg),) * 2)
    return replace(config, users=below)


def one_beam_straight_down(EIRP_density_dBm_Hz: float) -> LinkSetup:
    """Return a satellite with a single beam from 10 x 10 elements of 6 dBi."""
    beam_grid = BeamGrid(
        u_center=np.zeros(1),
        v_center=np.zeros(1),
        EIRP_density_dBm_Hz=np.array([EIRP_density_dBm_Hz]),
        channel=np.zeros(1, dtype=int),
        num_elements_u=10,
        num_elements_v=10,
        elements_face_beam=False,
    )
    unused = np.nan
    return LinkSetup(beam_grid.max_gain_dBi, unused, unused, unused, beam_grid)


def test_a_satellite_straight_overhead() -> None:
    """Satellite 1000 km above the user, 10 GHz, 30 MHz in three channels, PFD target -120 dBW/m^2/MHz.

    EIRP density. The sphere around the satellite through the user has 4 pi (1e6 m)^2 = 1.25664e13 m^2, which
    is 130.992 dB. The beam must send -120 + 130.992 = 10.992 dBW/MHz, or 10.992 + 30 - 60 = -19.008 dBm/Hz.

    Transmit power. A beam has one channel, 10 MHz: 10.992 + 10 = 20.992 dBW EIRP. The array has 100 elements
    of 6 dBi, 26 dBi, and does not steer: 20.992 - 26 = -5.008 dBW, 0.316 W.

    Path loss. The wavelength is c / 10 GHz = 0.0299792 m: 20 log10(4 pi 1e6 / 0.0299792) = 172.448 dB. With 1
    dB in the atmosphere and no steering loss straight up, 173.448 dB.

    Carrier. -19.008 + 30 - 173.448 = -162.456 dBm/Hz.

    Noise. A receiver with a noise figure of 2 (3.0103 dB) adds 290 K to the sky's 290 K:
    1.380649e-23 * 580 = 8.00776e-21 W/Hz = -200.965 dBW/Hz = -170.965 dBm/Hz.

    SNR. -162.456 + 170.965 = 8.509 dB, a ratio of 7.094. Nothing else transmits, so the SINR is the same.

    Throughput. 10 MHz * log2(1 + 7.094) = 30.17 Mbit/s.
    """
    EIRP_density_dBm_Hz = float(EIRP_density_for_PFD_dBm_Hz(-120, 1e6))
    assert EIRP_density_dBm_Hz == pytest.approx(-19.008, abs=1e-3)

    result = simulate(overhead_config(), link_setup=one_beam_straight_down(EIRP_density_dBm_Hz))
    assert result.service.slant_range_m.item() == pytest.approx(1e6, abs=0.01)
    assert result.service.elevation_deg.item() == pytest.approx(90, abs=1e-5)

    budget = result.link.budget
    assert result.link.signals.carrier_EIRP_density_dBm_Hz.item() == pytest.approx(-19.008, abs=1e-3)
    assert budget.PFD_dBW_m2_MHz.item() == pytest.approx(-120, abs=1e-6)
    assert budget.path_loss_dB.item() == pytest.approx(172.448, abs=1e-3)
    assert budget.rx_steering_loss_dB.item() == pytest.approx(0, abs=1e-6)
    assert budget.total_loss_dB.item() == pytest.approx(173.448, abs=1e-3)
    assert budget.carrier_density_dBm_Hz.item() == pytest.approx(-162.456, abs=1e-3)
    assert budget.noise_density_dBm_Hz.item() == pytest.approx(-170.965, abs=1e-3)
    assert budget.SNR_dB.item() == pytest.approx(8.509, abs=2e-3)
    assert budget.SINR_dB.item() == pytest.approx(8.509, abs=2e-3)
    assert result.link.throughput.throughput_bit_s.item() == pytest.approx(30.17e6, abs=0.01e6)


def test_the_power_that_this_beam_needs() -> None:
    """The transmit power worked out above: 0.316 W for 26 dBi, 10 MHz and a footprint of one point."""
    power_dBm = float(max_tx_power_dBm(-120, 26, 10e6, 1e6, min_elevation_deg=90))
    assert 10 ** (power_dBm / 10) / 1000 == pytest.approx(0.3157, abs=1e-4)

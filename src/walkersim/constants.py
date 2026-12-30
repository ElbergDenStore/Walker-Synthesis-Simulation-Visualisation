"""Physical constants and fixed antenna data, each defined once.

The C++ core has its own copy of those that its kernels use, under the same names, in
`src/core/physics/constants.hpp`. Change both together; `tests/test_constants.py` compares them.

There is one Earth, the WGS84 ellipsoid. Users stand on it, and orbit heights are measured from its equatorial
radius. A closed formula that needs a sphere (slant range, nadir angle, footprint) takes the equatorial radius
as well, so that a satellite stands as far from the Earth's centre in the formula as in the simulation. The
ellipsoid is up to 21 km lower at high latitudes; there the ground is that much further from the satellite.

A comment behind a constant names the MATLAB file it comes from.
"""

import math

# Earth
EARTH_RADIUS_EQUATOR_m = 6_378_137.0
EARTH_FLATTENING = 1 / 298.257223563  # WGS84, inside lla2ecef
# fast_walker_ecef, generate_walker_star_scenario, calculate_walker_star. MATLAB typed it as 6356752.3142,
# which moves a Walker Star satellite by 0.15 mm.
EARTH_RADIUS_POLE_m = EARTH_RADIUS_EQUATOR_m * (1 - EARTH_FLATTENING)
EARTH_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986004418e14  # fast_walker_ecef

# The Earth rotation angle, from the inertial x axis to the Greenwich meridian: its value at J2000.0
# (2000-01-01 12:00), and what the Earth turns relative to the stars in a day of 86400 s beyond one whole turn
# (IERS Conventions 2010, chapter 5).
J2000_JULIAN_DATE = 2_451_545.0
EARTH_TURNS_AT_J2000 = 0.7790572732640
EARTH_EXTRA_TURNS_PER_DAY = 0.00273781191135448
EARTH_ROTATION_RATE_rad_s = 2 * math.pi * (1 + EARTH_EXTRA_TURNS_PER_DAY) / 86400

# Radio propagation and noise
SPEED_OF_LIGHT_m_s = 299_792_458.0  # link_calc_matrix (physconst), useful_formulas
BOLTZMANN_J_K = 1.380649e-23  # exact, by the definition of the kelvin
NOISE_REFERENCE_TEMPERATURE_K = 290.0  # link_calc_matrix, receiver noise from the noise figure
FIXED_LOSS_SKY_TEMPERATURE_K = 290.0  # link_calc_matrix, antenna temperature when P.618 is not used

# Modified Shannon capacity, B * 0.56 * log2(1 + SINR / 2 dB): Mogensen et al., "LTE Capacity Compared to
# the Shannon Bound", VTC2007-Spring (calculate_throughput_matrix)
MODIFIED_SHANNON_BANDWIDTH_EFFICIENCY = 0.56
MODIFIED_SHANNON_SINR_EFFICIENCY_dB = 2.0

# Phased arrays
# Gain falls as cos(steering angle) to this power: PFD_calc, link_calc_matrix (receive side), both beam grids
STEERING_LOSS_COS_EXPONENT = 1.5
ARRAY_ELEMENT_GAIN_dBi = 6.0  # calculate_hexagonal_beams, calculate_oneweb_beams
SINC_HALF_POWER_ARGUMENT_rad = 1.391  # both beam grids: x where (sin(x) / x)^2 = 1/2

# The antenna whose beam size on the ground get_adjusted_tx_gain keeps at every height and frequency
REFERENCE_TX_GAIN_dBi = 42.0
REFERENCE_TX_FREQUENCY_Hz = 20e9
REFERENCE_TX_ORBIT_HEIGHT_m = 1_200_000.0

# OneWeb satellite, after its FCC filing (calculate_oneweb_beams)
ONEWEB_ORBIT_HEIGHT_m = 1_200_000.0
ONEWEB_NUM_BEAMS = 16
ONEWEB_NUM_ELEMENTS_U = 2
ONEWEB_NUM_ELEMENTS_V = 32
ONEWEB_PFD_dBW_m2_4kHz = -140.5

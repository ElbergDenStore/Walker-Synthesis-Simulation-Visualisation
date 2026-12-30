"""Physical constants and fixed antenna data, each defined once, with the MATLAB files that use it.

The C++ core has its own copy of those that its kernels use, under the same names, in
`src/core/physics/constants.hpp`. Change both together; `tests/test_constants.py` compares them.

Three descriptions of the Earth are in use. They stay separate, as in MATLAB, so that results match (D15):

- **Sphere of 6371 km** (`EARTH_RADIUS_MEAN_m`): slant range, transmit power and transmit gain from the
  satellite's side (PFD_calc.m, get_adjusted_tx_gain.m, gain_from_nadir_beam_size.m, useful_formulas.m) and
  the hexagonal beam grid (calculate_hexagonal_beams.m). MATLAB also spaces the equal-area users with it
  (generate_equal_area_ues.m), but the radius cancels out there.
- **Equatorial radius of 6378.137 km** (`EARTH_RADIUS_EQUATOR_m`): every orbit, as orbit radius = this + orbit
  height (fast_walker_ecef.m, generate_walker_star_scenario.m, calculate_walker_star.m,
  Constellation_simulator.m). Also the nadir angle at which a satellite sees a user, which selects the beam
  (beam_gain_and_interference.m), and the OneWeb beam grid (calculate_oneweb_beams.m).
- **WGS84 ellipsoid** (equatorial radius with `EARTH_FLATTENING`): the Earth-fixed positions of the users,
  through `lla2ecef` in Constellation_simulator.m. The seam spacing and the street of coverage of a Walker
  Star use the ellipsoid's radius at the lowest served latitude, from the equatorial radius and
  `EARTH_RADIUS_POLE_m`.

So the hexagonal beam grid is laid out with 6371 km but looked up with 6378.137 km.
"""

# Earth
EARTH_RADIUS_MEAN_m = 6_371_000.0
EARTH_RADIUS_EQUATOR_m = 6_378_137.0
EARTH_FLATTENING = 1 / 298.257223563  # WGS84, inside lla2ecef
# fast_walker_ecef, generate_walker_star_scenario, calculate_walker_star. MATLAB typed it as 6356752.3142,
# which moves a Walker Star satellite by 0.15 mm.
EARTH_RADIUS_POLE_m = EARTH_RADIUS_EQUATOR_m * (1 - EARTH_FLATTENING)
EARTH_GRAVITATIONAL_PARAMETER_m3_s2 = 3.986004418e14  # fast_walker_ecef
EARTH_ROTATION_RATE_rad_s = 7.2921150e-5  # fast_walker_ecef

# Greenwich mean sidereal time: angle at J2000.0 plus rate times days since then (fast_walker_ecef)
J2000_JULIAN_DATE = 2_451_545.0
GMST_AT_J2000_deg = 280.46061837
GMST_RATE_deg_per_day = 360.98564736629

# Radio propagation and noise
SPEED_OF_LIGHT_m_s = 299_792_458.0  # link_calc_matrix (physconst), useful_formulas
BOLTZMANN_J_K = 1.38e-23  # link_calc_matrix; rounded there, the exact value gives 0.002 dB more noise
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

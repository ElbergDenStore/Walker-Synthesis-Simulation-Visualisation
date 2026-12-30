#pragma once

#include <cstdint>
#include <span>

/// What the spot beams of the serving satellite radiate towards each user: the wanted signal from the nearest
/// beam, and interference from the other beams on the same channel. Beams of other satellites are not
/// counted.
///
/// A direction is a point (u, v), the direction cosines seen from the satellite, with straight down at the
/// origin. Its axes are those of the user who is looked at: u points north and v east at the user, not at the
/// satellite. All powers are EIRP densities towards the user, before any loss on the way.
///
/// The model is that of MATLAB's beam_gain_and_interference.m: the array factor of a uniform rectangular
/// array times a cosine power for the pattern of one element. src/walkersim/reference/beam_gain.py writes it
/// out.
namespace walkersim {

/// Marks a user without a serving beam, and an unused place in a list of neighbours.
constexpr std::int32_t NO_BEAM = -1;

/// The beams of one satellite and the uniform rectangular array, half-wavelength spaced, that forms them.
struct SatelliteBeams {
  std::span<const double> u_center;             ///< [beam]
  std::span<const double> v_center;             ///< [beam]
  std::span<const double> EIRP_density_dBm_Hz;  ///< [beam], at the beam's centre
  std::span<const std::int32_t> neighbours;     ///< [beam, neighbour], co-channel beams; NO_BEAM fills up
  int num_elements_u;
  int num_elements_v;
  bool elements_face_beam;            ///< elements are tilted to the beam's centre; otherwise straight down
  double steering_loss_cos_exponent;  ///< the gain of an element is cos(angle from its normal)^this
};

/// How much the interfering beams transmit.
struct InterferenceSettings {
  double resource_utilisation;  ///< share of time and band, 0 to 1, in which they transmit
  bool ignored;                 ///< leave interference out altogether
};

/// One element per user and time in every array, in any order that is the same for all of them.
struct BeamSignals {
  std::span<std::int32_t> serving_beam;
  std::span<double> carrier_EIRP_density_dBm_Hz;
  std::span<double> interference_EIRP_density_dBm_Hz;  ///< minus infinity if interference is ignored
};

/// Finds the serving beam of each user, and what it and its neighbours radiate towards the user.
///
/// The serving beam is the one whose centre is nearest in (u, v), however far away it is; of equally near
/// ones, the first. Elevation and azimuth are the direction in which the user sees the satellite. Where the
/// elevation or azimuth is NaN there is no link: the beam is NO_BEAM, the powers are NaN.
void compute_beam_signals(const SatelliteBeams& beams, double orbit_height_m,
                          const InterferenceSettings& interference, std::span<const double> elevation_deg,
                          std::span<const double> azimuth_deg, const BeamSignals& signals);

}  // namespace walkersim

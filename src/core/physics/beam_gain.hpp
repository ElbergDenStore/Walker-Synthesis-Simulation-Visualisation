#pragma once

#include <cstdint>
#include <vector>

#include "physics/satellite_frame.hpp"

/// What one spot beam of a satellite radiates in a given direction.
///
/// All beams are formed by one flat rectangular array, so each has the pattern of array_pattern.hpp around
/// its own centre. All satellites are alike and carry the same beams, each in its own frame.
///
/// All powers are EIRP densities, before any loss on the way. src/walkersim/reference/beam_gain.py writes the
/// model out in Python. The questions about many beams at once (which is nearest, what do all on one channel
/// radiate together) are answered by machinery/beam_pattern.hpp. Its sums use the formula in another order;
/// if the formula of `EIRP_density_mW_Hz` changes, change machinery/channel_table.cpp as well.
namespace walkersim {

/// Marks a user without a serving beam.
constexpr std::int32_t NO_BEAM = -1;

/// The beams of one satellite and the array that forms them.
struct SatelliteBeams {
  std::vector<double> u_center;             ///< [beam]
  std::vector<double> v_center;             ///< [beam]
  std::vector<double> EIRP_density_dBm_Hz;  ///< [beam], at the beam's centre
  std::vector<std::int32_t> channel;        ///< [beam], which part of the band it uses, from 0
  int num_elements_u;
  int num_elements_v;
  bool elements_face_beam;            ///< elements are tilted to the beam's centre; otherwise straight down
  double steering_loss_cos_exponent;  ///< the gain of an element is cos(angle from its normal)^this
};

/// What a beam radiates in a direction: the EIRP density it would have without steering loss, times the
/// square of the array factor (a field strength), times the gain of an element in that direction.
double EIRP_density_mW_Hz(const SatelliteBeams& beams, std::int32_t beam, const Direction& direction);

/// The EIRP density that a beam would have at its centre if its elements faced the centre. The EIRP of
/// `beams` is lower if they face straight down, because it is what the steering loss leaves.
double unsteered_EIRP_density_mW_Hz(const SatelliteBeams& beams, std::int32_t beam);

}  // namespace walkersim

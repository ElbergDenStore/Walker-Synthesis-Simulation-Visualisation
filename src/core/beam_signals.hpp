#pragma once

#include <cstdint>
#include <span>

#include "machinery/beam_pattern.hpp"
#include "physics/receive_antenna.hpp"
#include "physics/satellite_frame.hpp"
#include "physics/visibility.hpp"

/// The wanted signal of one user at one time, and everything on the same channel that disturbs it.
///
/// Every satellite carries the same beams, and all of them transmit. This puts together the beams
/// (physics/beam_gain.hpp), the user's antenna (physics/receive_antenna.hpp) and the distances.
/// src/walkersim/reference/beam_signals.py writes the model out.
namespace walkersim {

enum class InterferenceSources {
  none,
  serving_satellite,  ///< the other beams of the serving satellite that use the channel of the user's beam
  all_satellites,     ///< those, and the beams on that channel of every other satellite above the horizon
};

struct Interference {
  InterferenceSources sources;
  double resource_utilisation;  ///< share of time and band, 0 to 1, in which the interfering beams transmit
};

struct BeamSignal {
  std::int32_t serving_beam;           ///< of the serving satellite, the beam whose centre is nearest
  double carrier_EIRP_density_dBm_Hz;  ///< of that beam towards the user
  /// The EIRP density with which the serving satellite would have to transmit for the interference to arrive
  /// as strong as it does. So a satellite that is further away, or that the user's antenna does not point at,
  /// counts for less. Minus infinity without interference.
  double interference_EIRP_density_dBm_Hz;
};

/// `serving_satellite` is an index into `satellites`.
///
/// A satellite interferes when it stands above the user's horizon, also below the lowest elevation at which
/// it would serve: nothing but the Earth stops its signal. Its atmospheric loss is taken to be that of the
/// serving satellite.
BeamSignal beam_signal(const BeamPattern& beams, const Interference& interference,
                       const ReceiveAntenna& antenna, std::span<const SatelliteFrame> satellites,
                       int serving_satellite, const GroundUser& user);

}  // namespace walkersim

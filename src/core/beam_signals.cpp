#include "beam_signals.hpp"

#include <algorithm>
#include <cstddef>

#include "physics/decibels.hpp"

namespace walkersim {

namespace {

/// Sum over the satellites that do not serve the user, as EIRP density of the serving satellite.
double other_satellites_mW_Hz(const BeamPattern& beams, const ReceiveAntenna& antenna,
                              std::span<const SatelliteFrame> satellites, int serving_satellite,
                              std::int32_t serving_beam, const GroundUser& user) {
  const Vector3 to_serving_m = subtract(satellites[serving_satellite].position_m, user.position_m);
  const double serving_range_squared = dot(to_serving_m, to_serving_m);

  double sum_mW_Hz = 0;
  for (std::size_t sat = 0; sat < satellites.size(); ++sat) {
    const Vector3 to_satellite_m = subtract(satellites[sat].position_m, user.position_m);
    const bool is_above_horizon = dot(to_satellite_m, user.up) > 0;
    if (!is_above_horizon || static_cast<int>(sat) == serving_satellite) continue;

    const Direction direction = direction_to(satellites[sat], user.position_m);
    const double EIRP_density_mW_Hz = beams.co_channel_EIRP_density_mW_Hz(serving_beam, direction);
    const double path_gain = serving_range_squared / dot(to_satellite_m, to_satellite_m);
    const double receive_gain =
        relative_receive_gain(antenna, user, unit(to_serving_m), unit(to_satellite_m));
    sum_mW_Hz += EIRP_density_mW_Hz * path_gain * receive_gain;
  }
  return sum_mW_Hz;
}

}  // namespace

BeamSignal beam_signal(const BeamPattern& beams, const Interference& interference,
                       const ReceiveAntenna& antenna, std::span<const SatelliteFrame> satellites,
                       int serving_satellite, const GroundUser& user) {
  const Direction direction = direction_to(satellites[serving_satellite], user.position_m);
  const std::int32_t serving_beam = beams.nearest_beam(direction);

  const double carrier_mW_Hz = beams.EIRP_density_mW_Hz(serving_beam, direction);

  double interference_mW_Hz = 0;
  if (interference.sources != InterferenceSources::none && !beams.is_alone_on_channel(serving_beam)) {
    // The other beams on the channel radiate what is left of the sum of all. Where they radiate next to
    // nothing, rounding can leave less than nothing.
    interference_mW_Hz =
        std::max(beams.co_channel_EIRP_density_mW_Hz(serving_beam, direction) - carrier_mW_Hz, 0.0);
  }
  if (interference.sources == InterferenceSources::all_satellites) {
    interference_mW_Hz +=
        other_satellites_mW_Hz(beams, antenna, satellites, serving_satellite, serving_beam, user);
  }
  return {
      .serving_beam = serving_beam,
      .carrier_EIRP_density_dBm_Hz = to_dB(carrier_mW_Hz),
      .interference_EIRP_density_dBm_Hz = to_dB(interference.resource_utilisation * interference_mW_Hz),
  };
}

}  // namespace walkersim

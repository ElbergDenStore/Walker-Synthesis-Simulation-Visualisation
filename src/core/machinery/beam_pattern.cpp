#include "machinery/beam_pattern.hpp"

#include <algorithm>

namespace walkersim {

BeamPattern::BeamPattern(const SatelliteBeams& beams)
    : beams_(beams), nearest_beam_(beams.u_center, beams.v_center) {
  for (std::int32_t channel = 0; channel <= std::ranges::max(beams.channel); ++channel) {
    channels_.emplace_back(beams, channel);
  }
}

std::size_t BeamPattern::num_beams() const { return beams_.channel.size(); }

std::int32_t BeamPattern::nearest_beam(const Direction& direction) const {
  return nearest_beam_.find(direction);
}

double BeamPattern::EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const {
  return walkersim::EIRP_density_mW_Hz(beams_, beam, direction);
}

double BeamPattern::co_channel_EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const {
  return channels_[beams_.channel[beam]].EIRP_density_mW_Hz(direction);
}

bool BeamPattern::is_alone_on_channel(std::int32_t beam) const {
  return channels_[beams_.channel[beam]].num_beams() == 1;
}

}  // namespace walkersim

#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

#include "machinery/channel_table.hpp"
#include "machinery/nearest_beam.hpp"
#include "physics/beam_gain.hpp"

namespace walkersim {

/// The beams of one satellite, prepared once so that questions about all of them are quick to answer. A link
/// simulation asks millions of times, and a satellite can have more than a thousand beams.
///
/// The answers are those of the formula in physics/beam_gain.hpp applied to every beam.
class BeamPattern {
 public:
  explicit BeamPattern(const SatelliteBeams& beams);

  std::size_t num_beams() const;

  /// The beam whose centre is nearest in (u, v), however far away it is; of equally near ones, the first.
  std::int32_t nearest_beam(const Direction& direction) const;

  /// What one beam radiates in this direction.
  double EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const;

  /// The sum of all beams on the channel of `beam`, that beam included. None is left out for being far away.
  double co_channel_EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const;

  /// Whether no other beam uses the channel of `beam`.
  bool is_alone_on_channel(std::int32_t beam) const;

 private:
  SatelliteBeams beams_;
  NearestBeam nearest_beam_;
  std::vector<ChannelTable> channels_;  ///< [channel]
};

}  // namespace walkersim

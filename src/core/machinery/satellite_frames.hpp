#pragma once

#include <span>
#include <vector>

#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/satellite_frame.hpp"
#include "propagation/propagator.hpp"

namespace walkersim {

/// Position and axes of every satellite for some consecutive time steps, [time, satellite].
struct SatelliteFrameBlock {
  IndexRange steps;  ///< which time steps, counted from the start of the simulation
  std::size_t num_sats;
  std::vector<SatelliteFrame> frames;

  /// All satellites at one of these time steps, also counted from the start of the simulation.
  std::span<const SatelliteFrame> at(std::size_t step) const;
};

/// Moves the satellites through the time steps `steps` out of `times`, on all threads of the pool.
SatelliteFrameBlock satellite_frames(const Propagator& propagator, std::span<const double> times,
                                     const IndexRange& steps, ThreadPool& pool);

}  // namespace walkersim

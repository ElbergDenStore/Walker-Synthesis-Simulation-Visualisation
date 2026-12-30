#pragma once

#include <span>
#include <vector>

#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/visibility.hpp"
#include "propagation/propagator.hpp"

namespace walkersim {

/// Satellite positions for some consecutive time steps, one array per coordinate, each [time, satellite].
struct PositionBlock {
  IndexRange steps;
  std::size_t num_satellites;
  std::vector<double> x_m, y_m, z_m;

  /// All satellites at one time step, counted from the start of the simulation.
  SatellitePositions at(std::size_t step) const;
};

/// Asks the propagator for the time steps `steps` out of `times`, on all threads of the pool.
PositionBlock propagate(const Propagator& propagator, std::span<const double> times, const IndexRange& steps,
                        ThreadPool& pool);

}  // namespace walkersim

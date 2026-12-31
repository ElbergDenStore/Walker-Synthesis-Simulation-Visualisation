#pragma once

#include <cstddef>
#include <span>
#include <vector>

#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/visibility.hpp"
#include "propagation/propagator.hpp"

namespace walkersim {

/// How many time steps one thread asks a propagator for at a time. Affects only the speed.
constexpr std::size_t TIME_STEPS_PER_PROPAGATOR_CALL = 32;

/// Satellite positions for some consecutive time steps, one array per coordinate, each [time, satellite].
///
/// The visibility test runs over all satellites at one time. With each coordinate in an array of its own, the
/// compiler can handle several satellites per instruction.
struct PositionBlock {
  IndexRange steps;  ///< which time steps, counted from the start of the simulation
  std::size_t num_sats;
  std::vector<double> x_m, y_m, z_m;

  /// All satellites at one of these time steps, also counted from the start of the simulation.
  SatellitePositions at(std::size_t step) const;
};

/// Asks the propagator for the time steps `steps` out of `times`, on all threads of the pool.
PositionBlock propagate(const Propagator& propagator, std::span<const double> times, const IndexRange& steps,
                        ThreadPool& pool);

}  // namespace walkersim

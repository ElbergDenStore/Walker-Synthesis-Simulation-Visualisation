#pragma once

#include <cstdint>
#include <vector>

#include "machinery/position_block.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/backhaul.hpp"
#include "physics/visible_region.hpp"

namespace walkersim {

/// The satellites that can serve users at each of some consecutive time steps, listed without the others. So
/// a kernel that asks which satellites a user sees can ask it of these, and needs no rule about backhaul.
struct UsableSatellites {
  IndexRange steps;                     ///< which time steps, counted from the start of the simulation
  std::size_t num_sats;                 ///< of the whole constellation
  DistanceRange distance_from_center;   ///< of every satellite, usable or not, at all these time steps
  std::vector<std::size_t> num_usable;  ///< [time]

  /// Each [time, satellite]. In the row of a time step, only the first `num_usable` places are filled.
  std::vector<double> x_m, y_m, z_m;
  std::vector<std::int32_t> number;  ///< the satellite's index in the constellation

  /// The usable satellites at one of these time steps, also counted from the start of the simulation.
  SatellitePositions at(std::size_t step) const;
  /// The index in the constellation of a satellite of the list `at(step)`. NO_SATELLITE stays as it is.
  std::int32_t number_at(std::size_t step, std::int32_t place) const;
};

/// The satellites with backhaul at each time step of a block, found on all threads of the pool. Without a
/// `backhaul` (null), these are all satellites.
UsableSatellites usable_satellites(const PositionBlock& positions, const Backhaul* backhaul,
                                   ThreadPool& pool);

}  // namespace walkersim

#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "physics/backhaul.hpp"
#include "physics/visibility.hpp"
#include "propagation/propagator.hpp"

/// The simulation loop: move the satellites, and find what every user sees at every time.
///
/// The time steps are handled in blocks: first the positions of all satellites for one block, then which of
/// them can serve, then what each user sees during it. A satellite can serve while it has backhaul; without a
/// `backhaul` every satellite can. "Visible" means visible and able to serve from here on. The work inside a
/// block is shared between threads: each takes a group of users, and asks only about the satellites that this
/// group can see at all. That pays if users who follow each other in the list also stand near each other.
///
/// Neither the number of threads nor the block size changes any result, not even in the last bit.
namespace walkersim {

struct Simulation {
  const Propagator& propagator;
  std::span<const GroundUser> users;
  std::span<const double> seconds_since_epoch;  ///< the time steps
  double min_elevation_deg;
  const Backhaul* backhaul;  ///< null: a satellite needs no connection to the ground network
  int num_threads;
  std::size_t time_steps_per_block;  ///< satellite positions are held in memory for this many at a time
};

/// How often each user was covered: one number per user, summed over the time steps.
struct CoverageCounts {
  std::vector<std::int64_t> num_covered_steps;  ///< time steps with at least one visible satellite
  std::vector<std::int64_t> sum_visible;        ///< visible satellites, added up over the time steps
  std::vector<std::int64_t> min_visible;        ///< fewest visible satellites at any time step
  std::vector<std::int64_t> num_gaps;           ///< separate runs of time steps without a visible satellite
  std::vector<std::int64_t> longest_gap_steps;  ///< time steps in the longest of these runs
};

/// Only counts, so memory does not grow with the number of time steps.
CoverageCounts simulate_coverage(const Simulation& simulation);

/// The fields of ServingSatellite for each user and time, each in the order [ue, time].
struct ServiceHistory {
  std::vector<std::int32_t> num_visible;
  std::vector<std::int32_t> serving_satellite;
  std::vector<double> slant_range_m;
  std::vector<double> elevation_deg;
  std::vector<double> azimuth_deg;
};

/// Everything the link budget needs. Takes 32 bytes per user and time step.
ServiceHistory simulate_service(const Simulation& simulation);

}  // namespace walkersim

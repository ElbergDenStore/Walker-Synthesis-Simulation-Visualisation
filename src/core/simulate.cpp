#include "simulate.hpp"

#include <algorithm>
#include <limits>

#include "machinery/position_block.hpp"
#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"

namespace walkersim {

namespace {

/// How many users one thread takes at a time. Affects only the speed.
constexpr std::size_t USERS_PER_GROUP = 16;

}  // namespace

CoverageCounts simulate_coverage(const Simulation& simulation) {
  const auto& [propagator, users, times, min_elevation_deg, num_threads, time_steps_per_block] = simulation;
  CoverageCounts counts{
      .num_covered_steps = std::vector<std::int64_t>(users.size(), 0),
      .sum_visible = std::vector<std::int64_t>(users.size(), 0),
      .min_visible = std::vector<std::int64_t>(users.size(), std::numeric_limits<std::int64_t>::max()),
  };

  ThreadPool pool(num_threads);
  for (const IndexRange& block : split_into_ranges(times.size(), time_steps_per_block)) {
    const PositionBlock positions = propagate(propagator, times, block, pool);

    // Each user belongs to one group, so no two threads count for the same user.
    pool.parallel_for_ranges(users.size(), USERS_PER_GROUP, [&](const IndexRange& group) {
      for (std::size_t step = block.begin; step < block.end; ++step) {
        const SatellitePositions satellites = positions.at(step);
        for (std::size_t ue = group.begin; ue < group.end; ++ue) {
          const std::int64_t num_visible = count_visible(satellites, users[ue], min_elevation_deg);
          counts.num_covered_steps[ue] += num_visible > 0;
          counts.sum_visible[ue] += num_visible;
          counts.min_visible[ue] = std::min(counts.min_visible[ue], num_visible);
        }
      }
    });
  }
  return counts;
}

ServiceHistory simulate_service(const Simulation& simulation) {
  const auto& [propagator, users, times, min_elevation_deg, num_threads, time_steps_per_block] = simulation;
  const std::size_t num_cells = users.size() * times.size();
  ServiceHistory history{
      .num_visible = std::vector<std::int32_t>(num_cells),
      .serving_satellite = std::vector<std::int32_t>(num_cells),
      .slant_range_m = std::vector<double>(num_cells),
      .elevation_deg = std::vector<double>(num_cells),
      .azimuth_deg = std::vector<double>(num_cells),
  };

  ThreadPool pool(num_threads);
  for (const IndexRange& block : split_into_ranges(times.size(), time_steps_per_block)) {
    const PositionBlock positions = propagate(propagator, times, block, pool);

    pool.parallel_for_ranges(users.size(), USERS_PER_GROUP, [&](const IndexRange& group) {
      for (std::size_t step = block.begin; step < block.end; ++step) {
        const SatellitePositions satellites = positions.at(step);
        for (std::size_t ue = group.begin; ue < group.end; ++ue) {
          const ServingSatellite serving = find_serving_satellite(satellites, users[ue], min_elevation_deg);
          const std::size_t cell = ue * times.size() + step;
          history.num_visible[cell] = serving.num_visible;
          history.serving_satellite[cell] = serving.satellite;
          history.slant_range_m[cell] = serving.slant_range_m;
          history.elevation_deg[cell] = serving.elevation_deg;
          history.azimuth_deg[cell] = serving.azimuth_deg;
        }
      }
    });
  }
  return history;
}

}  // namespace walkersim

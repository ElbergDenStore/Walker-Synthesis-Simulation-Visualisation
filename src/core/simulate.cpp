#include "simulate.hpp"

#include "machinery/nearby_satellites.hpp"
#include "machinery/position_block.hpp"
#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "machinery/usable_satellites.hpp"

namespace walkersim {

namespace {

/// How many users one thread takes at a time. Affects only the speed.
constexpr std::size_t USERS_PER_GROUP = 32;

/// Adds the usable satellites that a group of users sees during a block of time steps to their counts.
void add_visible_satellites(const Simulation& simulation, const UsableSatellites& usable,
                            const IndexRange& user_group, CoverageTally& tally) {
  const auto users = simulation.users.subspan(user_group.begin, user_group.size());
  NearbySatellites nearby(usable, users, simulation.min_elevation_deg);
  for (std::size_t step = usable.steps.begin; step < usable.steps.end; ++step) {
    const std::vector<int> num_visible =
        count_visible(nearby.at(step).positions, users, simulation.min_elevation_deg);
    for (std::size_t ue = user_group.begin; ue < user_group.end; ++ue) {
      tally.add(ue, num_visible[ue - user_group.begin]);
    }
  }
}

/// Writes down which satellite serves each user of a group at each step of a block.
void record_serving_satellites(const Simulation& simulation, const UsableSatellites& usable,
                               const IndexRange& user_group, ServiceHistory& history) {
  const std::size_t num_times = simulation.seconds_since_epoch.size();
  const auto users = simulation.users.subspan(user_group.begin, user_group.size());
  NearbySatellites nearby(usable, users, simulation.min_elevation_deg);
  for (std::size_t step = usable.steps.begin; step < usable.steps.end; ++step) {
    const NearbyList satellites = nearby.at(step);
    const std::vector<ServingSatellite> serving_group =
        find_serving_satellites(satellites.positions, users, simulation.min_elevation_deg);
    for (std::size_t ue = user_group.begin; ue < user_group.end; ++ue) {
      const ServingSatellite& serving = serving_group[ue - user_group.begin];
      const std::size_t cell = ue * num_times + step;
      history.num_visible[cell] = serving.num_visible;
      history.serving_satellite[cell] = satellites.constellation_index_of(serving.satellite);
      history.slant_range_m[cell] = serving.slant_range_m;
      history.elevation_deg[cell] = serving.elevation_deg;
      history.azimuth_deg[cell] = serving.azimuth_deg;
    }
  }
}

std::vector<IndexRange> time_blocks(const Simulation& simulation) {
  return split_into_ranges(simulation.seconds_since_epoch.size(), simulation.time_steps_per_block);
}

}  // namespace

// Each user belongs to one group, so no two threads ever write to the results of the same user.

CoverageCounts simulate_coverage(const Simulation& simulation) {
  const std::size_t num_ues = simulation.users.size();
  CoverageTally tally(num_ues);

  ThreadPool pool(simulation.num_threads);
  for (const IndexRange& block : time_blocks(simulation)) {
    const PositionBlock positions =
        propagate(simulation.propagator, simulation.seconds_since_epoch, block, pool);
    const UsableSatellites usable = usable_satellites(positions, simulation.backhaul, pool);
    pool.parallel_for_ranges(num_ues, USERS_PER_GROUP, [&](const IndexRange& user_group) {
      add_visible_satellites(simulation, usable, user_group, tally);
    });
  }
  return tally.counts;
}

ServiceHistory simulate_service(const Simulation& simulation) {
  const std::size_t num_ues = simulation.users.size();
  const std::size_t num_cells = num_ues * simulation.seconds_since_epoch.size();
  ServiceHistory history{
      .num_visible = std::vector<std::int32_t>(num_cells),
      .serving_satellite = std::vector<std::int32_t>(num_cells),
      .slant_range_m = std::vector<double>(num_cells),
      .elevation_deg = std::vector<double>(num_cells),
      .azimuth_deg = std::vector<double>(num_cells),
  };

  ThreadPool pool(simulation.num_threads);
  for (const IndexRange& block : time_blocks(simulation)) {
    const PositionBlock positions =
        propagate(simulation.propagator, simulation.seconds_since_epoch, block, pool);
    const UsableSatellites usable = usable_satellites(positions, simulation.backhaul, pool);
    pool.parallel_for_ranges(num_ues, USERS_PER_GROUP, [&](const IndexRange& user_group) {
      record_serving_satellites(simulation, usable, user_group, history);
    });
  }
  return history;
}

}  // namespace walkersim

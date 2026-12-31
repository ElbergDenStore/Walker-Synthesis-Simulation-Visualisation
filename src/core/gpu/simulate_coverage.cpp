#include "gpu/simulate_coverage.hpp"

#include <algorithm>

#include "gpu/visibility_counter.hpp"
#include "machinery/position_block.hpp"
#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "machinery/usable_satellites.hpp"

namespace walkersim::gpu {

namespace {

/// How many users one thread takes at a time. Affects only the speed.
constexpr std::size_t USERS_PER_GROUP = 256;

/// Limits of one block. Four bytes per cell make 16 MB. The number of visibility tests keeps the device busy
/// for a fraction of a second, because the screen can stand still while an integrated GPU computes, and its
/// driver may stop a kernel that runs for seconds. Both affect only the speed.
constexpr std::size_t MAX_CELLS_PER_BLOCK = std::size_t{1} << 22;
constexpr std::size_t MAX_TESTS_PER_BLOCK = std::size_t{1} << 28;

std::size_t time_steps_per_block(const Simulation& simulation) {
  const std::size_t num_ues = simulation.users.size();
  const std::size_t num_sats = simulation.propagator.num_sats();
  const std::size_t fitting =
      std::min(MAX_CELLS_PER_BLOCK / num_ues, MAX_TESTS_PER_BLOCK / (num_ues * num_sats));
  return std::clamp(fitting, std::size_t{1}, simulation.time_steps_per_block);
}

/// Adds the counts of a block, `num_visible` [time, ue], to those of a group of users, and decides the cells
/// that the device could not.
void add_counts(const Simulation& simulation, const UsableSatellites& usable,
                std::span<const std::int32_t> num_visible, const IndexRange& user_group,
                CoverageTally& tally) {
  const std::size_t num_ues = simulation.users.size();
  for (std::size_t step = usable.steps.begin; step < usable.steps.end; ++step) {
    const auto of_step = num_visible.subspan((step - usable.steps.begin) * num_ues, num_ues);
    for (std::size_t ue = user_group.begin; ue < user_group.end; ++ue) {
      const std::int32_t count = of_step[ue] != UNDECIDED
                                     ? of_step[ue]
                                     : count_visible(usable.at(step), simulation.users.subspan(ue, 1),
                                                     simulation.min_elevation_deg)[0];
      tally.add(ue, count);
    }
  }
}

}  // namespace

CoverageCounts simulate_coverage(const Simulation& simulation, const cl::Device& device) {
  const std::size_t num_ues = simulation.users.size();
  const std::size_t steps_per_block = time_steps_per_block(simulation);
  VisibilityCounter counter(device, simulation.users, simulation.min_elevation_deg, steps_per_block);
  CoverageTally tally(num_ues);

  ThreadPool pool(simulation.num_threads);
  for (const IndexRange& block : split_into_ranges(simulation.seconds_since_epoch.size(), steps_per_block)) {
    const PositionBlock positions =
        propagate(simulation.propagator, simulation.seconds_since_epoch, block, pool);
    const UsableSatellites usable = usable_satellites(positions, simulation.backhaul, pool);
    const std::span<const std::int32_t> num_visible = counter.count(usable);
    pool.parallel_for_ranges(num_ues, USERS_PER_GROUP, [&](const IndexRange& user_group) {
      add_counts(simulation, usable, num_visible, user_group, tally);
    });
  }
  return tally.counts;
}

std::vector<std::int32_t> count_visible_on_device(const Simulation& simulation, const cl::Device& device) {
  const IndexRange all_steps = {0, simulation.seconds_since_epoch.size()};
  ThreadPool pool(simulation.num_threads);
  const PositionBlock positions =
      propagate(simulation.propagator, simulation.seconds_since_epoch, all_steps, pool);
  const UsableSatellites usable = usable_satellites(positions, simulation.backhaul, pool);
  VisibilityCounter counter(device, simulation.users, simulation.min_elevation_deg, all_steps.size());
  const std::span<const std::int32_t> num_visible = counter.count(usable);
  return {num_visible.begin(), num_visible.end()};
}

}  // namespace walkersim::gpu

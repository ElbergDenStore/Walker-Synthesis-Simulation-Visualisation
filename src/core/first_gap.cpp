#include "first_gap.hpp"

#include <tuple>
#include <vector>

#include "machinery/position_block.hpp"
#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "machinery/usable_satellites.hpp"

namespace walkersim {

namespace {

/// How many users one thread takes at a time. Affects only the speed.
constexpr std::size_t USERS_PER_GROUP = 256;

/// Which of two gaps the search reports: the earlier, then the one with the lower highest satellite, then
/// that of the first user.
bool comes_before(const CoverageGap& a, const CoverageGap& b) {
  return std::tie(a.time_step, a.best_elevation_deg, a.ue) <
         std::tie(b.time_step, b.best_elevation_deg, b.ue);
}

/// The first gap of a group of users during a block of time steps.
std::optional<CoverageGap> first_gap_of_group(const Simulation& simulation, const PositionBlock& positions,
                                              const UsableSatellites& usable, const IndexRange& user_group) {
  const auto users = simulation.users.subspan(user_group.begin, user_group.size());
  for (std::size_t step = positions.steps.begin; step < positions.steps.end; ++step) {
    const auto uncovered =
        find_deepest_gap(positions.at(step), usable.at(step).positions, users, simulation.min_elevation_deg);
    if (uncovered) {
      return CoverageGap{step, user_group.begin + uncovered->ue, uncovered->best_elevation_deg,
                         uncovered->num_in_view};
    }
  }
  return std::nullopt;
}

}  // namespace

// The blocks of time steps run one after the other, so the first block with a gap holds the earliest one.
// Inside a block, each group of users finds its own first gap, and the first of those is the answer.

std::optional<CoverageGap> find_first_gap(const Simulation& simulation) {
  const auto user_groups = split_into_ranges(simulation.users.size(), USERS_PER_GROUP);
  const auto time_blocks =
      split_into_growing_ranges(simulation.seconds_since_epoch.size(), simulation.time_steps_per_block);

  ThreadPool pool(simulation.num_threads);
  for (const IndexRange& block : time_blocks) {
    const PositionBlock positions =
        propagate(simulation.propagator, simulation.seconds_since_epoch, block, pool);
    const UsableSatellites usable = usable_satellites(positions, simulation.backhaul, pool);
    std::vector<std::optional<CoverageGap>> gap_of_group(user_groups.size());
    pool.parallel_for(user_groups.size(), [&](std::size_t group) {
      gap_of_group[group] = first_gap_of_group(simulation, positions, usable, user_groups[group]);
    });

    std::optional<CoverageGap> first;
    for (const auto& gap : gap_of_group) {
      if (gap && (!first || comes_before(*gap, *first))) first = gap;
    }
    if (first) return first;
  }
  return std::nullopt;
}

}  // namespace walkersim

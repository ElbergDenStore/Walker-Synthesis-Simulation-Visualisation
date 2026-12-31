#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <vector>

namespace walkersim {

/// How often each user was covered: one number per user, summed over the time steps.
struct CoverageCounts {
  std::vector<std::int64_t> num_covered_steps;  ///< time steps with at least one visible satellite
  std::vector<std::int64_t> sum_visible;        ///< visible satellites, added up over the time steps
  std::vector<std::int64_t> min_visible;        ///< fewest visible satellites at any time step
  std::vector<std::int64_t> num_gaps;           ///< separate runs of time steps without a visible satellite
  std::vector<std::int64_t> longest_gap_steps;  ///< time steps in the longest of these runs
};

/// Keeps the CoverageCounts while a simulation runs.
struct CoverageTally {
  CoverageCounts counts;
  std::vector<std::int64_t> current_gap_steps;  ///< [ue], how long each has been without a satellite

  explicit CoverageTally(std::size_t num_ues)
      : counts{
            .num_covered_steps = std::vector<std::int64_t>(num_ues, 0),
            .sum_visible = std::vector<std::int64_t>(num_ues, 0),
            .min_visible = std::vector<std::int64_t>(num_ues, std::numeric_limits<std::int64_t>::max()),
            .num_gaps = std::vector<std::int64_t>(num_ues, 0),
            .longest_gap_steps = std::vector<std::int64_t>(num_ues, 0),
        },
        current_gap_steps(num_ues, 0) {}

  /// Adds the next time step of one user. Call it for the time steps of a user in their order; different
  /// users can be added on different threads.
  void add(std::size_t ue, std::int64_t num_visible) {
    if (num_visible > 0) {
      counts.num_covered_steps[ue] += 1;
      current_gap_steps[ue] = 0;
    } else {
      current_gap_steps[ue] += 1;
      if (current_gap_steps[ue] == 1) counts.num_gaps[ue] += 1;
      counts.longest_gap_steps[ue] = std::max(counts.longest_gap_steps[ue], current_gap_steps[ue]);
    }
    counts.sum_visible[ue] += num_visible;
    counts.min_visible[ue] = std::min(counts.min_visible[ue], num_visible);
  }
};

}  // namespace walkersim

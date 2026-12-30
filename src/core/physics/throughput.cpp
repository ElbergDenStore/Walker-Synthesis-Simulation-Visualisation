#include "physics/throughput.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

#include "physics/decibels.hpp"

namespace walkersim {

void count_users_in_beam(std::span<const std::int32_t> serving_satellite,
                         std::span<const std::int32_t> serving_beam, std::size_t num_ues,
                         std::span<std::int32_t> users_in_beam) {
  if (serving_beam.empty()) return;
  const std::size_t num_times = serving_beam.size() / num_ues;
  const auto has_link = [&](std::size_t cell) {
    return serving_satellite[cell] >= 0 && serving_beam[cell] >= 0;
  };

  // One counter per beam of every satellite.
  const std::size_t num_satellites = std::max(std::ranges::max(serving_satellite), 0) + std::size_t{1};
  const std::size_t num_beams = std::max(std::ranges::max(serving_beam), 0) + std::size_t{1};
  std::vector<std::int32_t> counters(num_satellites * num_beams, 0);
  const auto counter_of = [&](std::size_t cell) {
    return serving_satellite[cell] * num_beams + serving_beam[cell];
  };

  for (std::size_t time = 0; time < num_times; ++time) {
    for (std::size_t ue = 0; ue < num_ues; ++ue) {
      const std::size_t cell = ue * num_times + time;
      if (has_link(cell)) counters[counter_of(cell)] += 1;
    }
    for (std::size_t ue = 0; ue < num_ues; ++ue) {
      const std::size_t cell = ue * num_times + time;
      users_in_beam[cell] = has_link(cell) ? counters[counter_of(cell)] : 0;
    }
    // Back to zero for the next time. Clearing only the counters in use is faster than clearing all.
    for (std::size_t ue = 0; ue < num_ues; ++ue) {
      const std::size_t cell = ue * num_times + time;
      if (has_link(cell)) counters[counter_of(cell)] = 0;
    }
  }
}

void compute_throughput(std::span<const double> SINR_dB, std::span<const std::int32_t> users_sharing,
                        double bandwidth_Hz, const SpectralEfficiency& efficiency,
                        std::span<double> throughput_bit_s) {
  for (std::size_t cell = 0; cell < SINR_dB.size(); ++cell) {
    if (std::isnan(SINR_dB[cell])) {
      throughput_bit_s[cell] = 0;
      continue;
    }
    const double effective_SINR = from_dB(SINR_dB[cell] - efficiency.SINR_efficiency_dB);
    const double bit_s_Hz = efficiency.bandwidth_efficiency * std::log2(1 + effective_SINR);
    throughput_bit_s[cell] = bandwidth_Hz / users_sharing[cell] * bit_s_Hz;
  }
}

}  // namespace walkersim

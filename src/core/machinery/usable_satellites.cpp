#include "machinery/usable_satellites.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace walkersim {

namespace {

/// How many time steps one thread takes at a time. Affects only the speed.
constexpr std::size_t TIME_STEPS_PER_ITEM = 4;

/// Fills the row of one time step.
void list_usable(const SatellitePositions& satellites, const Backhaul* backhaul, std::size_t row,
                 UsableSatellites& usable) {
  const auto is_usable = backhaul == nullptr ? std::vector<std::uint8_t>(usable.num_sats, 1)
                                             : satellites_with_backhaul(satellites, *backhaul);
  const std::size_t start_of_row = row * usable.num_sats;
  std::size_t next = start_of_row;
  for (std::size_t sat = 0; sat < usable.num_sats; ++sat) {
    if (!is_usable[sat]) continue;
    usable.x_m[next] = satellites.x_m[sat];
    usable.y_m[next] = satellites.y_m[sat];
    usable.z_m[next] = satellites.z_m[sat];
    usable.index_in_constellation[next] = static_cast<std::int32_t>(sat);
    ++next;
  }
  usable.num_usable[row] = next - start_of_row;
}

DistanceRange distance_range(const PositionBlock& positions) {
  double smallest_squared = std::numeric_limits<double>::infinity();
  double largest_squared = 0;
  for (std::size_t i = 0; i < positions.x_m.size(); ++i) {
    const Vector3 position_m = {positions.x_m[i], positions.y_m[i], positions.z_m[i]};
    smallest_squared = std::min(smallest_squared, dot(position_m, position_m));
    largest_squared = std::max(largest_squared, dot(position_m, position_m));
  }
  return {std::sqrt(smallest_squared), std::sqrt(largest_squared)};
}

}  // namespace

std::int32_t SatelliteList::constellation_index_of(std::int32_t place) const {
  return place == NO_SATELLITE ? NO_SATELLITE : index_in_constellation[place];
}

SatelliteList UsableSatellites::at(std::size_t step) const {
  const std::size_t row = step - steps.begin;
  const std::size_t first = row * num_sats;
  const std::size_t count = num_usable[row];
  return {
      .positions = {std::span(x_m).subspan(first, count), std::span(y_m).subspan(first, count),
                    std::span(z_m).subspan(first, count)},
      .index_in_constellation = std::span(index_in_constellation).subspan(first, count),
  };
}

UsableSatellites usable_satellites(const PositionBlock& positions, const Backhaul* backhaul,
                                   ThreadPool& pool) {
  const std::size_t num_steps = positions.steps.size();
  const std::vector<double> zeros(num_steps * positions.num_sats);
  UsableSatellites usable{
      .steps = positions.steps,
      .num_sats = positions.num_sats,
      .distance_from_center = distance_range(positions),
      .num_usable = std::vector<std::size_t>(num_steps),
      .x_m = zeros,
      .y_m = zeros,
      .z_m = zeros,
      .index_in_constellation = std::vector<std::int32_t>(num_steps * positions.num_sats),
  };
  pool.parallel_for_ranges(num_steps, TIME_STEPS_PER_ITEM, [&](const IndexRange& rows) {
    for (std::size_t row = rows.begin; row < rows.end; ++row) {
      list_usable(positions.at(positions.steps.begin + row), backhaul, row, usable);
    }
  });
  return usable;
}

}  // namespace walkersim

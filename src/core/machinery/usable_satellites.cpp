#include "machinery/usable_satellites.hpp"

namespace walkersim {

namespace {

/// How many time steps one thread takes at a time. Affects only the speed.
constexpr std::size_t TIME_STEPS_PER_ITEM = 4;

/// Fills the row of one time step.
void list_usable(const SatellitePositions& satellites, const Backhaul* backhaul, std::size_t row,
                 UsableSatellites& usable) {
  const auto is_usable = backhaul == nullptr ? std::vector<std::uint8_t>(usable.num_sats, 1)
                                             : satellites_with_backhaul(satellites, *backhaul);
  std::size_t place = row * usable.num_sats;
  for (std::size_t sat = 0; sat < usable.num_sats; ++sat) {
    if (!is_usable[sat]) continue;
    usable.x_m[place] = satellites.x_m[sat];
    usable.y_m[place] = satellites.y_m[sat];
    usable.z_m[place] = satellites.z_m[sat];
    usable.number[place] = static_cast<std::int32_t>(sat);
    ++place;
  }
  usable.num_usable[row] = place - row * usable.num_sats;
}

}  // namespace

SatellitePositions UsableSatellites::at(std::size_t step) const {
  const std::size_t row = step - steps.begin;
  const std::size_t first = row * num_sats;
  return {std::span(x_m).subspan(first, num_usable[row]), std::span(y_m).subspan(first, num_usable[row]),
          std::span(z_m).subspan(first, num_usable[row])};
}

std::int32_t UsableSatellites::number_at(std::size_t step, std::int32_t place) const {
  return place == NO_SATELLITE ? NO_SATELLITE : number[(step - steps.begin) * num_sats + place];
}

UsableSatellites usable_satellites(const PositionBlock& positions, const Backhaul* backhaul,
                                   ThreadPool& pool) {
  const std::size_t num_steps = positions.steps.size();
  const std::vector<double> zeros(num_steps * positions.num_sats);
  UsableSatellites usable{
      .steps = positions.steps,
      .num_sats = positions.num_sats,
      .num_usable = std::vector<std::size_t>(num_steps),
      .x_m = zeros,
      .y_m = zeros,
      .z_m = zeros,
      .number = std::vector<std::int32_t>(num_steps * positions.num_sats),
  };
  pool.parallel_for_ranges(num_steps, TIME_STEPS_PER_ITEM, [&](const IndexRange& rows) {
    for (std::size_t row = rows.begin; row < rows.end; ++row) {
      list_usable(positions.at(positions.steps.begin + row), backhaul, row, usable);
    }
  });
  return usable;
}

}  // namespace walkersim

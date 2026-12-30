#include "machinery/position_block.hpp"

namespace walkersim {

namespace {

/// How many time steps one thread asks for at a time. Affects only the speed.
constexpr std::size_t TIME_STEPS_PER_PROPAGATOR_CALL = 32;

}  // namespace

SatellitePositions PositionBlock::at(std::size_t step) const {
  const std::size_t first = (step - steps.begin) * num_satellites;
  return {std::span(x_m).subspan(first, num_satellites), std::span(y_m).subspan(first, num_satellites),
          std::span(z_m).subspan(first, num_satellites)};
}

PositionBlock propagate(const Propagator& propagator, std::span<const double> times, const IndexRange& steps,
                        ThreadPool& pool) {
  const std::size_t num_satellites = propagator.num_satellites();
  const std::vector<double> zeros(steps.size() * num_satellites);
  PositionBlock block{steps, num_satellites, zeros, zeros, zeros};

  const std::span<const double> block_times = times.subspan(steps.begin, steps.size());
  pool.parallel_for_ranges(steps.size(), TIME_STEPS_PER_PROPAGATOR_CALL, [&](const IndexRange& call) {
    std::vector<double> xyz_m(call.size() * num_satellites * 3);
    propagator.positions_ecef(block_times.subspan(call.begin, call.size()), xyz_m);

    // From x, y, z of each satellite in turn to one array per coordinate.
    const std::size_t first = call.begin * num_satellites;
    for (std::size_t i = 0; i < call.size() * num_satellites; ++i) {
      block.x_m[first + i] = xyz_m[3 * i];
      block.y_m[first + i] = xyz_m[3 * i + 1];
      block.z_m[first + i] = xyz_m[3 * i + 2];
    }
  });
  return block;
}

}  // namespace walkersim

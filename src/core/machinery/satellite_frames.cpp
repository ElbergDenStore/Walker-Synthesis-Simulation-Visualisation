#include "machinery/satellite_frames.hpp"

#include "propagation/velocity.hpp"

namespace walkersim {

namespace {

/// How many time steps one thread asks for at a time. Affects only the speed.
constexpr std::size_t TIME_STEPS_PER_PROPAGATOR_CALL = 32;

}  // namespace

std::span<const SatelliteFrame> SatelliteFrameBlock::at(std::size_t step) const {
  return std::span(frames).subspan((step - steps.begin) * num_sats, num_sats);
}

SatelliteFrameBlock satellite_frames(const Propagator& propagator, std::span<const double> times,
                                     const IndexRange& steps, ThreadPool& pool) {
  const std::size_t num_sats = propagator.num_sats();
  SatelliteFrameBlock block{steps, num_sats, std::vector<SatelliteFrame>(steps.size() * num_sats)};

  const std::span<const double> block_times = times.subspan(steps.begin, steps.size());
  pool.parallel_for_ranges(steps.size(), TIME_STEPS_PER_PROPAGATOR_CALL, [&](const IndexRange& call) {
    const std::span<const double> call_times = block_times.subspan(call.begin, call.size());
    std::vector<double> positions_m(call.size() * num_sats * 3);
    std::vector<double> velocities_m_s(positions_m.size());
    propagator.positions_ecef(call_times, positions_m);
    velocities_ecef(propagator, call_times, velocities_m_s);

    for (std::size_t i = 0; i < call.size() * num_sats; ++i) {
      const Vector3 position_m = {positions_m[3 * i], positions_m[3 * i + 1], positions_m[3 * i + 2]};
      const Vector3 velocity_m_s = {velocities_m_s[3 * i], velocities_m_s[3 * i + 1],
                                    velocities_m_s[3 * i + 2]};
      block.frames[call.begin * num_sats + i] = satellite_frame(position_m, velocity_m_s);
    }
  });
  return block;
}

}  // namespace walkersim

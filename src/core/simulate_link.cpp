#include "simulate_link.hpp"

#include <limits>

#include "machinery/ranges.hpp"
#include "machinery/satellite_frames.hpp"
#include "machinery/thread_pool.hpp"

namespace walkersim {

namespace {

/// How many users one thread takes at a time. Affects only the speed.
constexpr std::size_t USERS_PER_GROUP = 16;

/// Writes down what each user of a group receives at each step of a block.
void record_beam_signals(const LinkSimulation& simulation, const SatelliteFrameBlock& frames,
                         const IndexRange& user_group, BeamSignalHistory& history) {
  const std::size_t num_times = simulation.seconds_since_epoch.size();
  for (std::size_t step = frames.steps.begin; step < frames.steps.end; ++step) {
    for (std::size_t ue = user_group.begin; ue < user_group.end; ++ue) {
      const std::size_t cell = ue * num_times + step;
      const std::int32_t serving_satellite = simulation.serving_satellite[cell];
      if (serving_satellite == NO_SATELLITE) continue;
      const BeamSignal signal = beam_signal(simulation.beams, simulation.interference, simulation.antenna,
                                            frames.at(step), serving_satellite, simulation.users[ue]);
      history.serving_beam[cell] = signal.serving_beam;
      history.carrier_EIRP_density_dBm_Hz[cell] = signal.carrier_EIRP_density_dBm_Hz;
      history.interference_EIRP_density_dBm_Hz[cell] = signal.interference_EIRP_density_dBm_Hz;
    }
  }
}

}  // namespace

BeamSignalHistory simulate_link(const LinkSimulation& simulation) {
  constexpr double NOT_A_NUMBER = std::numeric_limits<double>::quiet_NaN();
  const std::size_t num_cells = simulation.serving_satellite.size();
  BeamSignalHistory history{
      .serving_beam = std::vector<std::int32_t>(num_cells, NO_BEAM),
      .carrier_EIRP_density_dBm_Hz = std::vector<double>(num_cells, NOT_A_NUMBER),
      .interference_EIRP_density_dBm_Hz = std::vector<double>(num_cells, NOT_A_NUMBER),
  };

  ThreadPool pool(simulation.num_threads);
  const std::size_t num_times = simulation.seconds_since_epoch.size();
  for (const IndexRange& block : split_into_ranges(num_times, simulation.time_steps_per_block)) {
    const SatelliteFrameBlock frames =
        satellite_frames(simulation.propagator, simulation.seconds_since_epoch, block, pool);
    pool.parallel_for_ranges(simulation.users.size(), USERS_PER_GROUP, [&](const IndexRange& user_group) {
      record_beam_signals(simulation, frames, user_group, history);
    });
  }
  return history;
}

}  // namespace walkersim

#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "physics/beam_signals.hpp"
#include "propagation/propagator.hpp"

/// The simulation loop of the downlink: the signals of the satellites' beams at every user and time.
///
/// Interference depends on where every satellite in the sky is, not only the serving one. So this moves the
/// satellites once more, block by block like simulate.hpp, instead of having their positions stored.
///
/// Neither the number of threads nor the block size changes any result, not even in the last bit.
namespace walkersim {

struct LinkSimulation {
  const Propagator& propagator;
  std::span<const GroundUser> users;
  std::span<const double> seconds_since_epoch;      ///< the time steps
  std::span<const std::int32_t> serving_satellite;  ///< [ue, time], as from simulate_service
  const BeamPattern& beams;
  Interference interference;
  ReceiveAntenna antenna;
  int num_threads;
  std::size_t time_steps_per_block;
};

/// The fields of BeamSignal for each user and time, each in the order [ue, time]. Without a serving satellite
/// the beam is NO_BEAM and the powers are NaN.
struct BeamSignalHistory {
  std::vector<std::int32_t> serving_beam;
  std::vector<double> carrier_EIRP_density_dBm_Hz;
  std::vector<double> interference_EIRP_density_dBm_Hz;
};

BeamSignalHistory simulate_link(const LinkSimulation& simulation);

}  // namespace walkersim

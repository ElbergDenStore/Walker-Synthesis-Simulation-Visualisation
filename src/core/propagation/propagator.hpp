#pragma once

#include <cstddef>
#include <span>

namespace walkersim {

/// Answers one question: where are the satellites at these times?
///
/// This is all the simulator knows about orbits. Each way of computing them (two-body motion, SGP4, later
/// the same on a GPU) is one class that implements these two functions. To add one, write the class in a file
/// of its own next to kepler_cpu, bind it in bindings_propagation.cpp, and give it a function that creates it
/// in src/walkersim/propagation.py. position_array.hpp has the steps that all of them share.
///
/// Time. A propagator is created for an epoch, a date in UTC. After that, time is plain seconds since that
/// epoch. Seconds stay small, so they resolve a few nanoseconds even after a year, whereas a full date in
/// one number is only good to about 40 microseconds, in which a satellite moves 0.3 m.
///
/// Positions are Earth-fixed (ECEF): x, y, z in metres in axes that turn with the Earth.
///
/// Threads. An implementation must allow calls from several threads at once, each with its own times and its
/// own output. The functions are const, and an implementation keeps no hidden state that they change.
class Propagator {
 public:
  virtual ~Propagator() = default;

  virtual std::size_t num_satellites() const = 0;

  /// Fills `positions_m` with x, y, z of every satellite at every time, in the order
  /// [time, satellite, xyz]: all satellites at the first time, then all at the second, and so on.
  /// The caller provides room for `seconds_since_epoch.size() * num_satellites() * 3` numbers.
  /// The times can be any, in any order.
  virtual void positions_ecef(std::span<const double> seconds_since_epoch,
                              std::span<double> positions_m) const = 0;
};

}  // namespace walkersim

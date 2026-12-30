#pragma once

#include <cstddef>
#include <span>

namespace walkersim {

/// Answers one question: where are the satellites at these times?
///
/// This is all the simulator knows about orbits; velocity.hpp derives velocities from it. Each way of
/// computing them (two-body motion, SGP4, later the same on a GPU) is one class that implements these two
/// functions.
///
/// To add one, touch these places and no others (docs/conventions.md, "Adding a propagator backend"):
///   1. src/core/propagation/<name>.hpp and .cpp: the class. The build finds the files by itself.
///      position_array.hpp has the steps that the classes share.
///   2. src/core/bindings_propagation.cpp: one `py::class_` block, and the #include of the header.
///   3. src/walkersim/propagation.py: a function that creates it, one line in `PROPAGATORS`, and the class in
///      the import from `walkersim._core`.
///   4. src/walkersim/config/simulation.py: its name in `PropagatorName`, the values that a configuration
///      allows.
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

  virtual std::size_t num_sats() const = 0;

  /// Fills `positions_m` with x, y, z of every satellite at every time, in the order
  /// [time, satellite, xyz]: all satellites at the first time, then all at the second, and so on.
  /// The caller provides room for `seconds_since_epoch.size() * num_sats() * 3` numbers.
  /// The times can be any, in any order.
  virtual void positions_ecef(std::span<const double> seconds_since_epoch,
                              std::span<double> positions_m) const = 0;
};

}  // namespace walkersim

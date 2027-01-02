#pragma once

#include <pybind11/pybind11.h>

#include <functional>
#include <vector>

#include "bindings_numpy.hpp"
#include "simulate.hpp"

namespace walkersim {

/// One of the functions that count coverage, on the processor or on a GPU.
using SimulateCoverage = std::function<CoverageCounts(const Simulation&)>;

/// Users on the ground from two arrays [ue], which must have the same length.
std::vector<GroundUser> ground_users(const DoubleArray& latitude_deg, const DoubleArray& longitude_deg);

/// A Simulation for arrays from Python, handed to `simulate` while other Python threads can run. Returns the
/// CoverageCounts as arrays [ue], by name.
pybind11::dict run_coverage(const SimulateCoverage& simulate, const Propagator& propagator,
                            const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                            const DoubleArray& seconds_since_epoch, double min_elevation_deg, int num_threads,
                            std::size_t time_steps_per_block, const Backhaul* backhaul);

}  // namespace walkersim

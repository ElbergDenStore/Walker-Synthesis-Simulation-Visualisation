#pragma once

#include <cstdint>
#include <vector>

#include "gpu/opencl.hpp"
#include "simulate.hpp"

/// `simulate_coverage` (simulate.hpp) with the visibility tests on an OpenCL device, in most cases a GPU.
///
/// Only the tests go there, because they are where the time goes: users x time steps x satellites of them.
/// Any propagator and any backhaul work, because the processor still computes positions and backhaul.
///
/// The device computes in single precision, as many GPUs, such as those inside Intel processors, have no
/// other. It marks each cell (a user at a time step) with a satellite so close to the elevation limit that
/// single precision could be wrong, and the processor counts those cells again with the kernel in
/// physics/visibility.cpp. So the result is the same as that of `simulate_coverage`, not approximately but in
/// every count.
namespace walkersim::gpu {

CoverageCounts simulate_coverage(const Simulation& simulation, const cl::Device& device);

/// What the device alone says, for tests and benchmarks: the number of visible satellites, or UNDECIDED, each
/// [time, ue]. All time steps are one block, so only for small simulations.
std::vector<std::int32_t> count_visible_on_device(const Simulation& simulation, const cl::Device& device);

}  // namespace walkersim::gpu

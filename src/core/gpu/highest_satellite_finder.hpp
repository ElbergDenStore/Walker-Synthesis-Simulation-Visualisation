#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "gpu/opencl.hpp"
#include "physics/highest_satellite.hpp"

namespace walkersim::gpu {

/// Text of highest_satellite.cl.
extern const char* const HIGHEST_SATELLITE_SOURCE;

/// Runs highest_satellite.cl on one device. The driver compiles it once, when the finder is made.
///
/// Its input is a wave: any number of points, each under one of any number of constellations. A device is
/// only quick when it gets very many points at once, more than the check of one constellation ever has.
class HighestSatelliteFinder {
 public:
  /// Stands in the place of a satellite where single precision cannot tell which one is highest. The same
  /// value is in highest_satellite.cl.
  static constexpr std::int32_t UNDECIDED = -1;

  explicit HighestSatelliteFinder(const cl::Device& device);

  /// What the device says: for each point the number of the highest satellite, counted within the
  /// constellation `pattern_of_point` it belongs to, or UNDECIDED.
  std::vector<std::int32_t> find(std::span<const SatellitePattern> patterns,
                                 std::span<const PointAndPhase> points,
                                 std::span<const std::int32_t> pattern_of_point);

  /// The sine of the elevation of the highest satellite, equal to `sine_of_highest_satellite` for every
  /// point.
  std::vector<double> sines(std::span<const SatellitePattern> patterns, std::span<const PointAndPhase> points,
                            std::span<const std::int32_t> pattern_of_point, int num_threads);

 private:
  /// The arguments of `find_highest` in highest_satellite.cl, in its order.
  using FindHighest =
      cl::KernelFunctor<cl::Buffer, cl::Buffer, cl::Buffer, cl::Buffer, cl::Buffer, cl_float, cl::Buffer>;

  cl::Context context_;
  cl::CommandQueue queue_;
  FindHighest find_highest_;
};

}  // namespace walkersim::gpu

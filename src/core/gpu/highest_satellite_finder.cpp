#include "gpu/highest_satellite_finder.hpp"

#include <algorithm>
#include <cmath>

#include "gpu/program.hpp"
#include "gpu/single_precision.hpp"
#include "machinery/ranges.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/constants.hpp"
#include "physics/visibility.hpp"

namespace walkersim::gpu {

namespace {

/// How many points one thread takes at a time. Affects only the speed.
constexpr std::size_t POINTS_PER_RANGE = 1024;

cl_float4 to_single(double x, double y, double z, double w = 0) {
  return {{static_cast<float>(x), static_cast<float>(y), static_cast<float>(z), static_cast<float>(w)}};
}

/// The same constellation with only this satellite.
SatellitePattern only(const SatellitePattern& pattern, std::size_t sat) {
  return {
      .orbit_radius_m = pattern.orbit_radius_m,
      .now_x = pattern.now_x.subspan(sat, 1),
      .now_y = pattern.now_y.subspan(sat, 1),
      .now_z = pattern.now_z.subspan(sat, 1),
      .later_x = pattern.later_x.subspan(sat, 1),
      .later_y = pattern.later_y.subspan(sat, 1),
      .later_z = pattern.later_z.subspan(sat, 1),
  };
}

}  // namespace

HighestSatelliteFinder::HighestSatelliteFinder(const cl::Device& device)
    : context_(device),
      queue_(context_, device),
      find_highest_(compile(context_, device, HIGHEST_SATELLITE_SOURCE), "find_highest") {}

std::vector<std::int32_t> HighestSatelliteFinder::find(std::span<const SatellitePattern> patterns,
                                                       std::span<const PointAndPhase> points,
                                                       std::span<const std::int32_t> pattern_of_point) {
  std::vector<cl_float4> now, later;
  std::vector<cl_int2> satellites_of_pattern;
  double smallest_orbit_radius_m = INFINITY;
  for (const SatellitePattern& pattern : patterns) {
    const cl_int first = static_cast<cl_int>(now.size());
    for (std::size_t sat = 0; sat < pattern.now_x.size(); ++sat) {
      now.push_back(to_single(pattern.now_x[sat], pattern.now_y[sat], pattern.now_z[sat]));
      later.push_back(to_single(pattern.later_x[sat], pattern.later_y[sat], pattern.later_z[sat]));
    }
    satellites_of_pattern.push_back({{first, static_cast<cl_int>(now.size())}});
    smallest_orbit_radius_m = std::min(smallest_orbit_radius_m, pattern.orbit_radius_m);
  }

  std::vector<cl_int2> satellites;
  std::vector<cl_float4> positions, verticals;
  for (std::size_t i = 0; i < points.size(); ++i) {
    const PointAndPhase& point = points[i];
    const double r = patterns[pattern_of_point[i]].orbit_radius_m;
    const GroundUser place =
        ground_user(point.latitude / RADIANS_PER_DEGREE, point.longitude / RADIANS_PER_DEGREE);
    const Vector3 position = scale(1 / r, place.position_m);
    satellites.push_back(satellites_of_pattern[pattern_of_point[i]]);
    positions.push_back(to_single(position[0], position[1], position[2], std::cos(point.phase)));
    verticals.push_back(to_single(place.up[0], place.up[1], place.up[2], std::sin(point.phase)));
  }

  // Both the best and the second can be wrong by the bound, in opposite directions.
  const double closest = 2 * largest_error_of_sine(EARTH_RADIUS_EQUATOR_m / smallest_orbit_radius_m);
  const cl::Buffer highest(context_, CL_MEM_WRITE_ONLY, points.size() * sizeof(std::int32_t));
  find_highest_(cl::EnqueueArgs(queue_, cl::NDRange(points.size())), copy_to_device(context_, now),
                copy_to_device(context_, later), copy_to_device(context_, satellites),
                copy_to_device(context_, positions), copy_to_device(context_, verticals),
                static_cast<float>(closest), highest);
  std::vector<std::int32_t> result(points.size());
  queue_.enqueueReadBuffer(highest, CL_TRUE, 0, result.size() * sizeof(std::int32_t), result.data());
  return result;
}

std::vector<double> HighestSatelliteFinder::sines(std::span<const SatellitePattern> patterns,
                                                  std::span<const PointAndPhase> points,
                                                  std::span<const std::int32_t> pattern_of_point,
                                                  int num_threads) {
  const std::vector<std::int32_t> highest = find(patterns, points, pattern_of_point);
  std::vector<double> sine(points.size());
  ThreadPool pool(num_threads);
  pool.parallel_for_ranges(points.size(), POINTS_PER_RANGE, [&](const IndexRange& range) {
    for (std::size_t i = range.begin; i < range.end; ++i) {
      const SatellitePattern& pattern = patterns[pattern_of_point[i]];
      const bool is_named = highest[i] >= 0 && highest[i] < static_cast<std::int32_t>(pattern.now_x.size());
      sine[i] = sine_of_highest_satellite(is_named ? only(pattern, highest[i]) : pattern, points[i]);
    }
  });
  return sine;
}

}  // namespace walkersim::gpu

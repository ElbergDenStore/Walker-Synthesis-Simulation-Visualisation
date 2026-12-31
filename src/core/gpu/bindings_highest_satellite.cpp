// The part of walkersim._gpu for the exact check. Python reaches it through
// walkersim/exact_coverage/device_waves.py.

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <cmath>
#include <stdexcept>
#include <utility>
#include <vector>

#include "bindings_numpy.hpp"
#include "gpu/devices.hpp"
#include "gpu/highest_satellite_finder.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim::gpu {

namespace {

/// Constellations and points as Python hands them over, checked.
struct Wave {
  std::vector<SatellitePattern> patterns;
  std::vector<PointAndPhase> points;
  std::span<const std::int32_t> pattern_of_point;
};

/// `directions` are [pattern][(now xyz, later xyz), satellite]. The wave refers to the arrays, so they must
/// outlive it.
Wave as_wave(const std::vector<double>& orbit_radius_m, const std::vector<DoubleArray>& directions,
             const DoubleArray& points, const IndexArray& pattern_of_point) {
  if (orbit_radius_m.size() != directions.size() || points.ndim() != 2 || points.shape(1) != 3 ||
      points.shape(0) == 0 || pattern_of_point.size() != points.shape(0)) {
    throw std::invalid_argument(
        "a wave needs one radius per pattern, points [point, 3], at least one, and "
        "one pattern per point");
  }
  check_indices("pattern_of_point", as_span(pattern_of_point), 0, directions.size());
  Wave wave;
  for (std::size_t pattern = 0; pattern < directions.size(); ++pattern) {
    const DoubleArray& of_pattern = directions[pattern];
    if (of_pattern.ndim() != 2 || of_pattern.shape(0) != 6 || of_pattern.shape(1) == 0) {
      throw std::invalid_argument(
          "the directions of a pattern must be [6, satellite], at least one satellite");
    }
    // The device passes over a satellite that is not a number; the processor does not.
    for (const double number : as_span(of_pattern)) {
      if (!std::isfinite(number)) throw std::invalid_argument("a satellite's direction is not finite");
    }
    const auto row = [&](py::ssize_t i) {
      return as_span(of_pattern).subspan(i * of_pattern.shape(1), of_pattern.shape(1));
    };
    wave.patterns.push_back({orbit_radius_m[pattern], row(0), row(1), row(2), row(3), row(4), row(5)});
  }
  const auto point = points.unchecked<2>();
  for (py::ssize_t i = 0; i < point.shape(0); ++i) {
    wave.points.push_back({point(i, 0), point(i, 1), point(i, 2)});
  }
  wave.pattern_of_point = as_span(pattern_of_point);
  return wave;
}

/// Hands results to NumPy.
template <typename Number>
py::array_t<Number> to_array(const std::vector<Number>& values) {
  return py::array_t<Number>(static_cast<py::ssize_t>(values.size()), values.data());
}

}  // namespace

void register_highest_satellite(py::module_& module) {
  py::class_<HighestSatelliteFinder>(module, "HighestSatelliteFinder",
                                     "The highest satellite above each point of a wave, on one device.")
      .def(py::init([](std::size_t device) { return HighestSatelliteFinder(find_devices().at(device)); }),
           "device"_a)
      .def(
          "sines",
          [](HighestSatelliteFinder& finder, const std::vector<double>& orbit_radius_m,
             const std::vector<DoubleArray>& directions, const DoubleArray& points,
             const IndexArray& pattern_of_point, int num_threads) {
            const Wave wave = as_wave(orbit_radius_m, directions, points, pattern_of_point);
            return to_array(finder.sines(wave.patterns, wave.points, wave.pattern_of_point, num_threads));
          },
          "orbit_radius_m"_a, "directions"_a, "points"_a, "pattern_of_point"_a, "num_threads"_a = 1,
          "The result of _core.highest_satellite for every point, [point].")
      .def(
          "find",
          [](HighestSatelliteFinder& finder, const std::vector<double>& orbit_radius_m,
             const std::vector<DoubleArray>& directions, const DoubleArray& points,
             const IndexArray& pattern_of_point) {
            const Wave wave = as_wave(orbit_radius_m, directions, points, pattern_of_point);
            return to_array(finder.find(wave.patterns, wave.points, wave.pattern_of_point));
          },
          "orbit_radius_m"_a, "directions"_a, "points"_a, "pattern_of_point"_a,
          "What the device alone says, [point]: a satellite of the pattern, or UNDECIDED_SATELLITE.");
  module.attr("UNDECIDED_SATELLITE") = std::int32_t{HighestSatelliteFinder::UNDECIDED};
}

}  // namespace walkersim::gpu

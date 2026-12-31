// Python bindings for what the exact check and its search compute: highest_satellite and one_place.

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <stdexcept>
#include <vector>

#include "bindings_numpy.hpp"
#include "one_place.hpp"
#include "physics/highest_satellite.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

/// The rows of an array [xyz, satellite].
std::span<const double> row(const DoubleArray& array, py::ssize_t number) {
  return as_span(array).subspan(number * array.shape(1), array.shape(1));
}

py::array_t<double> highest_satellite(double orbit_radius_m, const DoubleArray& now, const DoubleArray& later,
                                      const DoubleArray& points, int rank) {
  if (now.ndim() != 2 || later.ndim() != 2 || now.shape(0) != 3 || later.shape(0) != 3 ||
      now.shape(1) != later.shape(1)) {
    throw std::invalid_argument("now and later must both be [xyz, satellite], of the same length");
  }
  if (points.ndim() != 2 || points.shape(1) != 3) {
    throw std::invalid_argument("points must be [point, (latitude, longitude, phase)]");
  }
  if (rank < 1 || rank > LARGEST_RANK) {
    throw std::invalid_argument("rank must be from 1, the highest satellite, to LARGEST_RANK");
  }
  const SatellitePattern pattern = {
      .orbit_radius_m = orbit_radius_m,
      .now_x = row(now, 0),
      .now_y = row(now, 1),
      .now_z = row(now, 2),
      .later_x = row(later, 0),
      .later_y = row(later, 1),
      .later_z = row(later, 2),
  };
  py::array_t<double> sines(points.shape(0));
  const auto point = points.unchecked<2>();
  double* const sine = sines.mutable_data();
  const py::gil_scoped_release release;
  for (py::ssize_t i = 0; i < point.shape(0); ++i) {
    sine[i] = sine_of_highest_satellite(pattern, {point(i, 0), point(i, 1), point(i, 2)}, rank);
  }
  return sines;
}

}  // namespace

void register_exact_coverage(py::module_& module) {
  module.def("highest_satellite", &highest_satellite, "orbit_radius_m"_a, "now"_a, "later"_a, "points"_a,
             "rank"_a = 1,
             "The sine of the elevation of the highest satellite, or of the one of this rank, [point]. `now` "
             "and `later` are the unit "
             "vectors [xyz, satellite] of SatellitePattern (highest_satellite.hpp), `points` are [point, "
             "(latitude, longitude, phase)] in radians.");
  module.attr("LARGEST_RANK") = LARGEST_RANK;
  module.def(
      "best_elevations_deg",
      [](const std::vector<CircularOrbit>& orbits, const DoubleArray& inclination_rad,
         const EarthFrame& earth_frame, double latitude_deg, double longitude_deg, double seconds_since_epoch,
         int rank) {
        if (rank < 1) throw std::invalid_argument("rank must be 1, the highest satellite, or more");
        return DoubleArray(py::cast(best_elevations_deg(orbits, as_span(inclination_rad), earth_frame,
                                                        ground_user(latitude_deg, longitude_deg),
                                                        seconds_since_epoch, rank)));
      },
      "orbits"_a, "inclination_rad"_a, "earth_frame"_a, "latitude_deg"_a, "longitude_deg"_a,
      "seconds_since_epoch"_a, "rank"_a = 1, "best_elevations_deg in one_place.hpp, [inclination].");
}

}  // namespace walkersim

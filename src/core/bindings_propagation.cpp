// Python bindings for orbits: walker_elements, geodesy, earth_frame and the propagators.

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <stdexcept>
#include <string>

#include "bindings_numpy.hpp"
#include "physics/geodesy.hpp"
#include "physics/walker_elements.hpp"
#include "propagation/earth_frame.hpp"
#include "propagation/kepler_cpu.hpp"
#include "propagation/sgp4_cpu.hpp"
#include "propagation/sgp4_mean_elements.hpp"
#include "propagation/velocity.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

/// Creates the [time, satellite, xyz] array and lets `propagate(times, positions)` fill it. Other Python
/// threads can run meanwhile.
template <typename Propagate>
py::array_t<double> new_positions(const DoubleArray& seconds, std::size_t num_sats, Propagate propagate) {
  const std::size_t num_times = seconds.size();
  py::array_t<double> positions({num_times, num_sats, std::size_t{3}});
  const std::span<const double> times = as_span(seconds);
  const std::span<double> output(positions.mutable_data(), positions.size());
  py::gil_scoped_release release;
  propagate(times, output);
  return positions;
}

void register_walker_elements(py::module_& module) {
  py::class_<CircularOrbit>(module, "CircularOrbit", "A circular orbit and the satellite's place on it.")
      .def(py::init<double, double, double, double>(), "radius_m"_a, "inclination_rad"_a,
           "ascending_node_rad"_a, "argument_of_latitude_rad"_a)
      .def_readonly("radius_m", &CircularOrbit::radius_m)
      .def_readonly("inclination_rad", &CircularOrbit::inclination_rad)
      .def_readonly("ascending_node_rad", &CircularOrbit::ascending_node_rad)
      .def_readonly("argument_of_latitude_rad", &CircularOrbit::argument_of_latitude_rad);

  py::class_<WalkerDelta>(module, "WalkerDelta")
      .def(py::init<double, double, int, int, int>(), "orbit_height_m"_a, "inclination_deg"_a, "num_planes"_a,
           "sats_per_plane"_a, "phasing"_a);
  py::class_<WalkerStar>(module, "WalkerStar")
      .def(py::init<double, double, int, int, double>(), "orbit_height_m"_a, "inclination_deg"_a,
           "num_planes"_a, "sats_per_plane"_a, "seam_ratio"_a);
  module.def("walker_delta_orbits", &walker_delta_orbits);
  module.def("walker_star_orbits", &walker_star_orbits);
}

void register_propagators(py::module_& module) {
  py::class_<UtcEpoch>(module, "UtcEpoch", "A UTC date as a Julian date in two parts.")
      .def(py::init<double, double>(), "julian_day"_a, "day_fraction"_a)
      .def_readonly("julian_day", &UtcEpoch::julian_day)
      .def_readonly("day_fraction", &UtcEpoch::day_fraction);
  py::class_<UniformRotation>(module, "UniformRotation",
                              "The Earth turns at a constant rate about the z axis of the orbits.")
      .def(py::init<double, double>(), "angle_at_epoch_rad"_a, "rate_rad_s"_a)
      .def_readonly("angle_at_epoch_rad", &UniformRotation::angle_at_epoch_rad)
      .def_readonly("rate_rad_s", &UniformRotation::rate_rad_s);
  py::class_<Iau2006>(module, "Iau2006", "Orbits in axes fixed to the stars; the Earth's axis moves.")
      .def(py::init<UtcEpoch>(), "epoch"_a)
      .def_readonly("epoch", &Iau2006::epoch);
  module.def("equator_of_date", &equator_of_date, "epoch"_a,
             "The uniform rotation of the real Earth, about its axis at the epoch.");
  module.def("inertial_to_ecef", py::overload_cast<const EarthFrame&, double>(&inertial_to_ecef),
             "earth_frame"_a, "seconds_since_epoch"_a,
             "The 3 x 3 matrix from inertial to Earth-fixed coordinates.");

  py::class_<Propagator>(module, "Propagator", "Satellite positions at given times.")
      .def_property_readonly("num_sats", &Propagator::num_sats)
      .def(
          "positions_ecef",
          [](const Propagator& self, const DoubleArray& seconds) {
            return new_positions(seconds, self.num_sats(),
                                 [&](auto times, auto output) { self.positions_ecef(times, output); });
          },
          "seconds_since_epoch"_a, "Earth-fixed positions in metres, [time, satellite, xyz].");
  module.def(
      "velocities_ecef",
      [](const Propagator& propagator, const DoubleArray& seconds) {
        return new_positions(seconds, propagator.num_sats(),
                             [&](auto times, auto output) { velocities_ecef(propagator, times, output); });
      },
      "propagator"_a, "seconds_since_epoch"_a, "Earth-fixed velocities in m/s, [time, satellite, xyz].");
  py::class_<KeplerCpu, Propagator>(module, "KeplerCpu", "Two-body motion on circular orbits.")
      .def(py::init<const std::vector<CircularOrbit>&, const EarthFrame&>(), "orbits"_a, "earth_frame"_a)
      .def(
          "positions_inertial",
          [](const KeplerCpu& self, const DoubleArray& seconds) {
            return new_positions(seconds, self.num_sats(),
                                 [&](auto times, auto output) { self.positions_inertial(times, output); });
          },
          "seconds_since_epoch"_a, "Inertial positions in metres, [time, satellite, xyz].");
}

void register_sgp4(py::module_& module) {
  py::class_<Sgp4MeanElements>(module, "Sgp4MeanElements", "An orbit as SGP4 averages it, in TEME axes.")
      .def(py::init<double, double, double, double, double, double>(), "mean_motion_rad_s"_a,
           "eccentricity"_a, "inclination_rad"_a, "ascending_node_rad"_a, "argument_of_perigee_rad"_a,
           "mean_anomaly_rad"_a)
      .def_readonly("mean_motion_rad_s", &Sgp4MeanElements::mean_motion_rad_s)
      .def_readonly("eccentricity", &Sgp4MeanElements::eccentricity)
      .def_readonly("inclination_rad", &Sgp4MeanElements::inclination_rad)
      .def_readonly("ascending_node_rad", &Sgp4MeanElements::ascending_node_rad)
      .def_readonly("argument_of_perigee_rad", &Sgp4MeanElements::argument_of_perigee_rad)
      .def_readonly("mean_anomaly_rad", &Sgp4MeanElements::mean_anomaly_rad);
  module.def("sgp4_mean_elements", &sgp4_mean_elements, "orbits"_a, "epoch"_a, "earth_frame"_a,
             "Designed circular orbits as SGP4 mean elements.");

  py::class_<TwoLineElement>(module, "TwoLineElement")
      .def(py::init<std::string, std::string>(), "line1"_a, "line2"_a);
  py::class_<Sgp4Cpu, Propagator>(module, "Sgp4Cpu", "SGP4, from mean elements or two-line elements.")
      .def(py::init<const std::vector<Sgp4MeanElements>&, const UtcEpoch&>(), "elements"_a, "epoch"_a)
      .def(py::init<const std::vector<TwoLineElement>&, const UtcEpoch&>(), "elements"_a, "epoch"_a)
      .def(
          "positions_teme",
          [](const Sgp4Cpu& self, const DoubleArray& seconds) {
            return new_positions(seconds, self.num_sats(),
                                 [&](auto times, auto output) { self.positions_teme(times, output); });
          },
          "seconds_since_epoch"_a, "Positions in metres in TEME axes, [time, satellite, xyz].");
}

/// The number of points in an array that holds three numbers for each.
py::ssize_t num_points(const DoubleArray& points) {
  if (points.ndim() != 2) throw std::invalid_argument("the points must be a table, [point, coordinate]");
  if (points.shape(1) != 3) {
    throw std::invalid_argument("a point must have three numbers in its row, not " +
                                std::to_string(points.shape(1)));
  }
  return points.shape(0);
}

void register_geodesy(py::module_& module) {
  module.def(
      "geodetic_to_ecef",
      [](const DoubleArray& geodetic) {
        py::array_t<double> positions({num_points(geodetic), py::ssize_t{3}});
        const auto input = geodetic.unchecked<2>();
        auto output = positions.mutable_unchecked<2>();
        for (py::ssize_t point = 0; point < input.shape(0); ++point) {
          const Vector3 ecef = geodetic_to_ecef({input(point, 0), input(point, 1), input(point, 2)});
          for (int axis = 0; axis < 3; ++axis) output(point, axis) = ecef[axis];
        }
        return positions;
      },
      "[point, (latitude_deg, longitude_deg, height_m)] to [point, xyz] in metres.");
  module.def(
      "ecef_to_geodetic",
      [](const DoubleArray& positions_m) {
        py::array_t<double> geodetic({num_points(positions_m), py::ssize_t{3}});
        const auto input = positions_m.unchecked<2>();
        auto output = geodetic.mutable_unchecked<2>();
        for (py::ssize_t point = 0; point < input.shape(0); ++point) {
          const GeodeticPosition position =
              ecef_to_geodetic({input(point, 0), input(point, 1), input(point, 2)});
          output(point, 0) = position.latitude_deg;
          output(point, 1) = position.longitude_deg;
          output(point, 2) = position.height_m;
        }
        return geodetic;
      },
      "[point, xyz] in metres to [point, (latitude_deg, longitude_deg, height_m)].");
}

}  // namespace

void register_propagation(py::module_& module) {
  register_walker_elements(module);
  register_propagators(module);
  register_sgp4(module);
  register_geodesy(module);
}

}  // namespace walkersim

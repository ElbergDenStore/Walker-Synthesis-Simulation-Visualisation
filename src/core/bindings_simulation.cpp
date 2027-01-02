// Python bindings for the visibility kernel and the simulation loop.

#include "bindings_simulation.hpp"

#include <pybind11/functional.h>
#include <pybind11/native_enum.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <memory>
#include <optional>
#include <stdexcept>
#include <vector>

#include "bindings_backhaul.hpp"
#include "bindings_numpy.hpp"
#include "first_gap.hpp"
#include "machinery/thread_pool.hpp"
#include "physics/visible_region.hpp"
#include "simulate.hpp"
#include "simulate_link.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

constexpr std::size_t DEFAULT_TIME_STEPS_PER_BLOCK = 256;

/// Hands the vector's memory to a NumPy array of the given shape, without copying.
template <typename Number>
py::array_t<Number> to_numpy(std::vector<Number>&& values, const std::vector<py::ssize_t>& shape) {
  auto owner = std::make_unique<std::vector<Number>>(std::move(values));
  const Number* data = owner->data();
  py::capsule free_when_done(owner.release(),
                             [](void* vector) { delete static_cast<std::vector<Number>*>(vector); });
  return py::array_t<Number>(shape, data, free_when_done);
}

/// Without users or times there is nothing to count, and no fewest number of visible satellites.
void check_not_empty(const std::vector<GroundUser>& users, const DoubleArray& seconds_since_epoch) {
  if (users.empty() || seconds_since_epoch.size() == 0) {
    throw std::invalid_argument("a simulation needs at least one user and one time step");
  }
}

/// Runs `simulate_coverage`, `simulate_service` or `find_first_gap` while other Python threads can run.
template <typename Simulate>
auto run_simulation(Simulate simulate, const Propagator& propagator, const std::vector<GroundUser>& users,
                    const DoubleArray& seconds_since_epoch, double min_elevation_deg, int num_threads,
                    std::size_t time_steps_per_block, const Backhaul* backhaul) {
  check_not_empty(users, seconds_since_epoch);
  if (backhaul != nullptr) check_links_exist(*backhaul, propagator.num_sats());
  const Simulation simulation = {
      .propagator = propagator,
      .users = users,
      .seconds_since_epoch = as_span(seconds_since_epoch),
      .min_elevation_deg = min_elevation_deg,
      .backhaul = backhaul,
      .num_threads = num_threads,
      .time_steps_per_block = time_steps_per_block,
  };
  const py::gil_scoped_release release;
  return simulate(simulation);
}

py::dict coverage(const Propagator& propagator, const DoubleArray& latitude_deg,
                  const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                  double min_elevation_deg, int num_threads, std::size_t time_steps_per_block,
                  const Backhaul* backhaul) {
  return run_coverage(simulate_coverage, propagator, latitude_deg, longitude_deg, seconds_since_epoch,
                      min_elevation_deg, num_threads, time_steps_per_block, backhaul);
}

py::object first_gap(const Propagator& propagator, const DoubleArray& latitude_deg,
                     const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                     double min_elevation_deg, int num_threads, std::size_t time_steps_per_block,
                     const Backhaul* backhaul) {
  const std::optional<CoverageGap> gap =
      run_simulation(find_first_gap, propagator, ground_users(latitude_deg, longitude_deg),
                     seconds_since_epoch, min_elevation_deg, num_threads, time_steps_per_block, backhaul);
  if (!gap) return py::none();
  return py::make_tuple(gap->time_step, gap->ue, gap->best_elevation_deg, gap->num_in_view);
}

py::dict service(const Propagator& propagator, const DoubleArray& latitude_deg,
                 const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                 double min_elevation_deg, int num_threads, std::size_t time_steps_per_block,
                 const Backhaul* backhaul) {
  ServiceHistory history =
      run_simulation(simulate_service, propagator, ground_users(latitude_deg, longitude_deg),
                     seconds_since_epoch, min_elevation_deg, num_threads, time_steps_per_block, backhaul);
  const std::vector<py::ssize_t> ue_time = {latitude_deg.size(), seconds_since_epoch.size()};
  return py::dict("num_visible"_a = to_numpy(std::move(history.num_visible), ue_time),
                  "serving_satellite"_a = to_numpy(std::move(history.serving_satellite), ue_time),
                  "slant_range_m"_a = to_numpy(std::move(history.slant_range_m), ue_time),
                  "elevation_deg"_a = to_numpy(std::move(history.elevation_deg), ue_time),
                  "azimuth_deg"_a = to_numpy(std::move(history.azimuth_deg), ue_time));
}

py::dict beam_signals(const Propagator& propagator, const BeamPattern& beams, const DoubleArray& latitude_deg,
                      const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                      const py::object& serving_satellite, InterferenceSources interference,
                      double resource_utilisation, RxAntenna rx_antenna, double rx_gain_dBi, int num_threads,
                      std::size_t time_steps_per_block) {
  const std::vector<GroundUser> users = ground_users(latitude_deg, longitude_deg);
  check_not_empty(users, seconds_since_epoch);
  const IndexArray serving =
      index_array("serving_satellite", serving_satellite, NO_SATELLITE, propagator.num_sats());
  if (serving.ndim() != 2 || serving.shape(0) != latitude_deg.size() ||
      serving.shape(1) != seconds_since_epoch.size()) {
    throw std::invalid_argument("serving_satellite must be [ue, time]");
  }
  const LinkSimulation simulation = {
      .propagator = propagator,
      .users = users,
      .seconds_since_epoch = as_span(seconds_since_epoch),
      .serving_satellite = as_span(serving),
      .beams = beams,
      .interference = {.sources = interference, .resource_utilisation = resource_utilisation},
      .antenna = {.kind = rx_antenna, .gain_dBi = rx_gain_dBi},
      .num_threads = num_threads,
      .time_steps_per_block = time_steps_per_block,
  };
  BeamSignalHistory history;
  {
    const py::gil_scoped_release release;
    history = simulate_link(simulation);
  }
  const std::vector<py::ssize_t> ue_time = {latitude_deg.size(), seconds_since_epoch.size()};
  return py::dict(
      "serving_beam"_a = to_numpy(std::move(history.serving_beam), ue_time),
      "carrier_EIRP_density_dBm_Hz"_a = to_numpy(std::move(history.carrier_EIRP_density_dBm_Hz), ue_time),
      "interference_EIRP_density_dBm_Hz"_a =
          to_numpy(std::move(history.interference_EIRP_density_dBm_Hz), ue_time));
}

void register_beam_signals(py::module_& module) {
  py::native_enum<InterferenceSources>(module, "InterferenceSources", "enum.Enum")
      .value("none", InterferenceSources::none)
      .value("serving_satellite", InterferenceSources::serving_satellite)
      .value("all_satellites", InterferenceSources::all_satellites)
      .finalize();
  module.def("beam_signals", &beam_signals, "propagator"_a, "beams"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "serving_satellite"_a, py::kw_only(), "interference"_a,
             "resource_utilisation"_a, "rx_antenna"_a, "rx_gain_dBi"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK,
             "Serving beam, carrier and interference of each user at each time, arrays [ue, time].");
}

/// The kernels for one user and one time, for the tests.
void register_kernels(py::module_& module) {
  module.def(
      "visible_satellites",
      [](const DoubleArray& satellites_m, double latitude_deg, double longitude_deg,
         double min_elevation_deg) {
        const SatelliteCoordinates coordinates(satellites_m);
        const SatellitePositions satellites = coordinates.positions();
        const std::vector<GroundUser> users = {ground_user(latitude_deg, longitude_deg)};
        const int num_visible = count_visible(satellites, users, min_elevation_deg)[0];
        const ServingSatellite serving = find_serving_satellites(satellites, users, min_elevation_deg)[0];
        return py::make_tuple(num_visible, serving.num_visible, serving.satellite, serving.slant_range_m,
                              serving.elevation_deg, serving.azimuth_deg);
      },
      "satellites_m"_a, "latitude_deg"_a, "longitude_deg"_a, "min_elevation_deg"_a,
      "For satellites [satellite, xyz]: the result of count_visible, then the fields of ServingSatellite.");
  module.def(
      "space_visible_from",
      [](const DoubleArray& latitude_deg, const DoubleArray& longitude_deg, double min_elevation_deg,
         double smallest_distance_m, double largest_distance_m) {
        const SpaceAbovePlane space =
            space_visible_from(ground_users(latitude_deg, longitude_deg), min_elevation_deg,
                               {smallest_distance_m, largest_distance_m});
        return py::make_tuple(space.up, space.height_m);
      },
      "latitude_deg"_a, "longitude_deg"_a, "min_elevation_deg"_a, "smallest_distance_m"_a,
      "largest_distance_m"_a, "The unit vector and the height of the plane (visible_region.hpp).");
  module.def(
      "parallel_for",
      [](std::size_t num_items, const std::function<void(std::size_t)>& function, int num_threads) {
        const py::gil_scoped_release release;
        ThreadPool pool(num_threads);
        pool.parallel_for(num_items, [&](std::size_t item) {
          const py::gil_scoped_acquire acquire;
          function(item);
        });
      },
      "num_items"_a, "function"_a, "num_threads"_a, "ThreadPool::parallel_for with a Python function.");
}

}  // namespace

std::vector<GroundUser> ground_users(const DoubleArray& latitude_deg, const DoubleArray& longitude_deg) {
  if (latitude_deg.ndim() != 1 || longitude_deg.ndim() != 1 || latitude_deg.size() != longitude_deg.size()) {
    throw std::invalid_argument("latitude_deg and longitude_deg must both be [ue], of the same length");
  }
  std::vector<GroundUser> users;
  for (py::ssize_t ue = 0; ue < latitude_deg.size(); ++ue) {
    users.push_back(ground_user(latitude_deg.at(ue), longitude_deg.at(ue)));
  }
  return users;
}

py::dict run_coverage(const SimulateCoverage& simulate, const Propagator& propagator,
                      const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                      const DoubleArray& seconds_since_epoch, double min_elevation_deg, int num_threads,
                      std::size_t time_steps_per_block, const Backhaul* backhaul) {
  CoverageCounts counts =
      run_simulation(simulate, propagator, ground_users(latitude_deg, longitude_deg), seconds_since_epoch,
                     min_elevation_deg, num_threads, time_steps_per_block, backhaul);
  const std::vector<py::ssize_t> per_ue = {latitude_deg.size()};
  return py::dict("num_covered_steps"_a = to_numpy(std::move(counts.num_covered_steps), per_ue),
                  "sum_visible"_a = to_numpy(std::move(counts.sum_visible), per_ue),
                  "min_visible"_a = to_numpy(std::move(counts.min_visible), per_ue),
                  "num_gaps"_a = to_numpy(std::move(counts.num_gaps), per_ue),
                  "longest_gap_steps"_a = to_numpy(std::move(counts.longest_gap_steps), per_ue));
}

void register_simulation(py::module_& module) {
  module.def("simulate_coverage", &coverage, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK, "backhaul"_a = py::none(),
             "Counts per user, arrays [ue].");
  module.def("find_first_gap", &first_gap, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK, "backhaul"_a = py::none(),
             "The first gap in coverage as (time step, user, best elevation in degrees, satellites in view), "
             "or None.");
  module.def("simulate_service", &service, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK, "backhaul"_a = py::none(),
             "The serving satellite of each user at each time, arrays [ue, time].");
  register_beam_signals(module);
  register_kernels(module);
}

}  // namespace walkersim

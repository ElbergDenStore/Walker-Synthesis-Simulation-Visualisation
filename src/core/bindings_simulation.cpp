// Python bindings for the visibility kernel and the simulation loop.

#include <pybind11/functional.h>
#include <pybind11/pybind11.h>

#include <memory>
#include <optional>
#include <stdexcept>
#include <vector>

#include "bindings_numpy.hpp"
#include "first_gap.hpp"
#include "machinery/thread_pool.hpp"
#include "simulate.hpp"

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

/// Runs `simulate_coverage`, `simulate_service` or `find_first_gap` while other Python threads can run.
template <typename Simulate>
auto run_simulation(Simulate simulate, const Propagator& propagator, const std::vector<GroundUser>& users,
                    const DoubleArray& seconds_since_epoch, double min_elevation_deg, int num_threads,
                    std::size_t time_steps_per_block) {
  const Simulation simulation = {
      .propagator = propagator,
      .users = users,
      .seconds_since_epoch = as_span(seconds_since_epoch),
      .min_elevation_deg = min_elevation_deg,
      .num_threads = num_threads,
      .time_steps_per_block = time_steps_per_block,
  };
  const py::gil_scoped_release release;
  return simulate(simulation);
}

py::dict coverage(const Propagator& propagator, const DoubleArray& latitude_deg,
                  const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                  double min_elevation_deg, int num_threads, std::size_t time_steps_per_block) {
  CoverageCounts counts =
      run_simulation(simulate_coverage, propagator, ground_users(latitude_deg, longitude_deg),
                     seconds_since_epoch, min_elevation_deg, num_threads, time_steps_per_block);
  const std::vector<py::ssize_t> per_ue = {latitude_deg.size()};
  return py::dict("num_covered_steps"_a = to_numpy(std::move(counts.num_covered_steps), per_ue),
                  "sum_visible"_a = to_numpy(std::move(counts.sum_visible), per_ue),
                  "min_visible"_a = to_numpy(std::move(counts.min_visible), per_ue),
                  "num_gaps"_a = to_numpy(std::move(counts.num_gaps), per_ue),
                  "longest_gap_steps"_a = to_numpy(std::move(counts.longest_gap_steps), per_ue));
}

py::object first_gap(const Propagator& propagator, const DoubleArray& latitude_deg,
                     const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                     double min_elevation_deg, int num_threads, std::size_t time_steps_per_block) {
  const std::optional<CoverageGap> gap =
      run_simulation(find_first_gap, propagator, ground_users(latitude_deg, longitude_deg),
                     seconds_since_epoch, min_elevation_deg, num_threads, time_steps_per_block);
  if (!gap) return py::none();
  return py::make_tuple(gap->time_step, gap->ue, gap->best_elevation_deg);
}

py::dict service(const Propagator& propagator, const DoubleArray& latitude_deg,
                 const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                 double min_elevation_deg, int num_threads, std::size_t time_steps_per_block) {
  ServiceHistory history =
      run_simulation(simulate_service, propagator, ground_users(latitude_deg, longitude_deg),
                     seconds_since_epoch, min_elevation_deg, num_threads, time_steps_per_block);
  const std::vector<py::ssize_t> ue_time = {latitude_deg.size(), seconds_since_epoch.size()};
  return py::dict("num_visible"_a = to_numpy(std::move(history.num_visible), ue_time),
                  "serving_satellite"_a = to_numpy(std::move(history.serving_satellite), ue_time),
                  "slant_range_m"_a = to_numpy(std::move(history.slant_range_m), ue_time),
                  "elevation_deg"_a = to_numpy(std::move(history.elevation_deg), ue_time),
                  "azimuth_deg"_a = to_numpy(std::move(history.azimuth_deg), ue_time));
}

/// The kernels for one user and one time, for the tests.
void register_kernels(py::module_& module) {
  module.def(
      "visible_satellites",
      [](const DoubleArray& satellites_m, double latitude_deg, double longitude_deg,
         double min_elevation_deg) {
        const auto xyz = satellites_m.unchecked<2>();
        std::vector<double> x_m, y_m, z_m;
        for (py::ssize_t sat = 0; sat < xyz.shape(0); ++sat) {
          x_m.push_back(xyz(sat, 0));
          y_m.push_back(xyz(sat, 1));
          z_m.push_back(xyz(sat, 2));
        }
        const SatellitePositions satellites{x_m, y_m, z_m};
        const GroundUser user = ground_user(latitude_deg, longitude_deg);
        const ServingSatellite serving = find_serving_satellite(satellites, user, min_elevation_deg);
        return py::make_tuple(count_visible(satellites, user, min_elevation_deg), serving.num_visible,
                              serving.satellite, serving.slant_range_m, serving.elevation_deg,
                              serving.azimuth_deg);
      },
      "satellites_m"_a, "latitude_deg"_a, "longitude_deg"_a, "min_elevation_deg"_a,
      "For satellites [satellite, xyz]: the result of count_visible, then the fields of ServingSatellite.");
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

void register_simulation(py::module_& module) {
  module.def("simulate_coverage", &coverage, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK, "Counts per user, arrays [ue].");
  module.def("find_first_gap", &first_gap, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK,
             "The first gap in coverage as (time step, user, best elevation in degrees), or None.");
  module.def("simulate_service", &service, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK,
             "The serving satellite of each user at each time, arrays [ue, time].");
  register_kernels(module);
}

}  // namespace walkersim

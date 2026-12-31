// The Python module walkersim._gpu: the simulation loop on an OpenCL device. Python reaches it through
// walkersim/gpu.py.

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <algorithm>
#include <cstdint>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

#include "bindings_simulation.hpp"
#include "gpu/devices.hpp"
#include "gpu/simulate_coverage.hpp"
#include "gpu/visibility_counter.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim::gpu {

void register_highest_satellite(py::module_& module);  // bindings_highest_satellite.cpp

namespace {

/// Positions are held in memory for at most this many time steps at a time.
constexpr std::size_t DEFAULT_TIME_STEPS_PER_BLOCK = 1024;

/// The device with this index in the list that `find_devices` returns.
cl::Device device_at(std::int64_t index) {
  const std::vector<cl::Device> devices = find_devices();
  if (index < 0 || index >= std::ssize(devices)) {
    throw std::invalid_argument("there is no OpenCL device " + std::to_string(index) + ": this machine has " +
                                std::to_string(devices.size()) + ", counted from 0");
  }
  return devices[index];
}

py::dict coverage(std::int64_t device, const Propagator& propagator, const DoubleArray& latitude_deg,
                  const DoubleArray& longitude_deg, const DoubleArray& seconds_since_epoch,
                  double min_elevation_deg, int num_threads, std::size_t time_steps_per_block,
                  const Backhaul* backhaul) {
  const auto on_device = [&](const Simulation& simulation) {
    if (simulation.propagator.num_sats() == 0) {
      throw std::invalid_argument("a device needs at least one satellite");
    }
    return simulate_coverage(simulation, device_at(device));
  };
  return run_coverage(on_device, propagator, latitude_deg, longitude_deg, seconds_since_epoch,
                      min_elevation_deg, num_threads, time_steps_per_block, backhaul);
}

py::array_t<std::int32_t> visible_on_device(std::int64_t device, const Propagator& propagator,
                                            const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                                            const DoubleArray& seconds_since_epoch,
                                            double min_elevation_deg) {
  const std::vector<GroundUser> users = ground_users(latitude_deg, longitude_deg);
  const Simulation simulation = {
      .propagator = propagator,
      .users = users,
      .seconds_since_epoch = as_span(seconds_since_epoch),
      .min_elevation_deg = min_elevation_deg,
      .backhaul = nullptr,
      .num_threads = 1,
      .time_steps_per_block = 1,
  };
  const std::vector<std::int32_t> num_visible = count_visible_on_device(simulation, device_at(device));
  py::array_t<std::int32_t> result({seconds_since_epoch.size(), latitude_deg.size()});
  std::copy(num_visible.begin(), num_visible.end(), result.mutable_data());
  return result;
}

/// An OpenCL failure says which function failed; add the number that says why.
void translate_opencl_error(std::exception_ptr exception) {
  try {
    if (exception) std::rethrow_exception(exception);
  } catch (const cl::Error& error) {
    const std::string message =
        std::string("OpenCL: ") + error.what() + " failed with error " + std::to_string(error.err());
    py::set_error(PyExc_RuntimeError, message.c_str());
  }
}

}  // namespace

PYBIND11_MODULE(_gpu, module) {
  module.doc() = "The simulation loop of walkersim on an OpenCL device";
  py::module_::import("walkersim._core");  // knows the propagators that the functions below take
  py::register_local_exception_translator(translate_opencl_error);

  py::class_<DeviceDescription>(module, "DeviceDescription", "One OpenCL device of this machine.")
      .def_readonly("name", &DeviceDescription::name)
      .def_readonly("platform", &DeviceDescription::platform)
      .def_readonly("driver_version", &DeviceDescription::driver_version)
      .def_readonly("is_gpu", &DeviceDescription::is_gpu)
      .def_readonly("has_double_precision", &DeviceDescription::has_double_precision);
  module.def(
      "devices",
      [] {
        std::vector<DeviceDescription> descriptions;
        for (const cl::Device& device : find_devices()) descriptions.push_back(describe(device));
        return descriptions;
      },
      "All OpenCL devices. The other functions take an index into this list.");
  module.def("simulate_coverage", &coverage, "device"_a, "propagator"_a, "latitude_deg"_a, "longitude_deg"_a,
             "seconds_since_epoch"_a, "min_elevation_deg"_a, "num_threads"_a = 1,
             "time_steps_per_block"_a = DEFAULT_TIME_STEPS_PER_BLOCK, "backhaul"_a = py::none(),
             "The counts of _core.simulate_coverage, arrays [ue].");
  module.attr("UNDECIDED") = UNDECIDED;
  module.def("visible_on_device", &visible_on_device, "device"_a, "propagator"_a, "latitude_deg"_a,
             "longitude_deg"_a, "seconds_since_epoch"_a, "min_elevation_deg"_a,
             "What the device alone says, [time, ue]: visible satellites, or UNDECIDED.");
  register_highest_satellite(module);
}

}  // namespace walkersim::gpu

// Python bindings for the downlink: beam patterns, their signals at the users, link_budget and throughput.

#include <pybind11/native_enum.h>
#include <pybind11/pybind11.h>

#include <stdexcept>
#include <vector>

#include "bindings_numpy.hpp"
#include "physics/beam_gain.hpp"
#include "physics/link_budget.hpp"
#include "physics/throughput.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

template <typename Number>
std::span<Number> as_writable_span(py::array_t<Number>& array) {
  return {array.mutable_data(), static_cast<std::size_t>(array.size())};
}

std::vector<py::ssize_t> shape_of(const py::array& array) {
  return {array.shape(), array.shape() + array.ndim()};
}

void check_same_shape(const py::array& first, std::initializer_list<py::array> others) {
  for (const py::array& other : others) {
    if (shape_of(other) != shape_of(first)) throw std::invalid_argument("the arrays differ in shape");
  }
}

py::dict link_budget(double frequency_Hz, RxAntenna rx_antenna, double rx_gain_dBi, double noise_figure_dB,
                     const DoubleArray& carrier_EIRP_density_dBm_Hz,
                     const DoubleArray& interference_EIRP_density_dBm_Hz, const DoubleArray& slant_range_m,
                     const DoubleArray& elevation_deg, const DoubleArray& atmospheric_loss_dB,
                     const DoubleArray& sky_temperature_K) {
  check_same_shape(slant_range_m, {carrier_EIRP_density_dBm_Hz, interference_EIRP_density_dBm_Hz,
                                   elevation_deg, atmospheric_loss_dB, sky_temperature_K});
  const Receiver receiver = {
      .frequency_Hz = frequency_Hz,
      .antenna = {.kind = rx_antenna, .gain_dBi = rx_gain_dBi},
      .noise_figure_dB = noise_figure_dB,
  };
  const LinkInputs inputs = {
      .carrier_EIRP_density_dBm_Hz = as_span(carrier_EIRP_density_dBm_Hz),
      .interference_EIRP_density_dBm_Hz = as_span(interference_EIRP_density_dBm_Hz),
      .slant_range_m = as_span(slant_range_m),
      .elevation_deg = as_span(elevation_deg),
      .atmospheric_loss_dB = as_span(atmospheric_loss_dB),
      .sky_temperature_K = as_span(sky_temperature_K),
  };
  py::dict arrays;
  // Creates one result array, stores it under its name, and lets the kernel write into it.
  const auto new_result = [&](const char* name) {
    py::array_t<double> array(shape_of(slant_range_m));
    arrays[name] = array;
    return as_writable_span(array);
  };
  const LinkResults results = {
      .path_loss_dB = new_result("path_loss_dB"),
      .rx_steering_loss_dB = new_result("rx_steering_loss_dB"),
      .total_loss_dB = new_result("total_loss_dB"),
      .PFD_dBW_m2_MHz = new_result("PFD_dBW_m2_MHz"),
      .carrier_density_dBm_Hz = new_result("carrier_density_dBm_Hz"),
      .interference_density_dBm_Hz = new_result("interference_density_dBm_Hz"),
      .noise_density_dBm_Hz = new_result("noise_density_dBm_Hz"),
      .SNR_dB = new_result("SNR_dB"),
      .SIR_dB = new_result("SIR_dB"),
      .SINR_dB = new_result("SINR_dB"),
  };
  {
    py::gil_scoped_release release;
    compute_link_budget(receiver, inputs, results);
  }
  return arrays;
}

py::array_t<std::int32_t> users_in_beam(const py::object& serving_satellite, const py::object& serving_beam) {
  const IndexArray satellites = index_array("serving_satellite", serving_satellite, NO_SATELLITE, NO_LIMIT);
  const IndexArray beams = index_array("serving_beam", serving_beam, NO_BEAM, NO_LIMIT);
  check_same_shape(beams, {satellites});
  if (beams.ndim() != 2) throw std::invalid_argument("the arrays must be [ue, time]");
  py::array_t<std::int32_t> users(shape_of(beams));
  count_users_in_beam(as_span(satellites), as_span(beams), beams.shape(0), as_writable_span(users));
  return users;
}

py::array_t<double> throughput(const DoubleArray& SINR_dB, const py::object& users_sharing,
                               double beam_bandwidth_Hz, double bandwidth_efficiency,
                               double SINR_efficiency_dB) {
  const IndexArray users = index_array("users_sharing", users_sharing, 0, NO_LIMIT);
  check_same_shape(SINR_dB, {users});
  const SpectralEfficiency efficiency = {
      .bandwidth_efficiency = bandwidth_efficiency,
      .SINR_efficiency_dB = SINR_efficiency_dB,
  };
  py::array_t<double> throughput_bit_s(shape_of(SINR_dB));
  compute_throughput(as_span(SINR_dB), as_span(users), beam_bandwidth_Hz, efficiency,
                     as_writable_span(throughput_bit_s));
  return throughput_bit_s;
}

}  // namespace

void register_link(py::module_& module) {
  py::native_enum<RxAntenna>(module, "RxAntenna", "enum.Enum")
      .value("flat_array", RxAntenna::flat_array)
      .value("dish", RxAntenna::dish)
      .finalize();
  module.def("link_budget", &link_budget, py::kw_only(), "frequency_Hz"_a, "rx_antenna"_a, "rx_gain_dBi"_a,
             "noise_figure_dB"_a, "carrier_EIRP_density_dBm_Hz"_a, "interference_EIRP_density_dBm_Hz"_a,
             "slant_range_m"_a, "elevation_deg"_a, "atmospheric_loss_dB"_a, "sky_temperature_K"_a,
             "Losses, noise, SNR, SIR and SINR for each user and time (link_budget.hpp).");
  module.def("users_in_beam", &users_in_beam, "serving_satellite"_a, "serving_beam"_a,
             "Users that share the beam, for each user and time (throughput.hpp).");
  module.def("throughput", &throughput, py::kw_only(), "SINR_dB"_a, "users_sharing"_a, "beam_bandwidth_Hz"_a,
             "bandwidth_efficiency"_a, "SINR_efficiency_dB"_a,
             "Throughput in bit/s for each user and time (throughput.hpp).");
}

}  // namespace walkersim

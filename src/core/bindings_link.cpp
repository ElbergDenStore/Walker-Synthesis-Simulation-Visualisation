// Python bindings for the link kernels: beam_gain, link_budget and throughput.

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

py::dict beam_signals(const DoubleArray& u_center, const DoubleArray& v_center,
                      const DoubleArray& EIRP_density_dBm_Hz, const IndexArray& neighbours,
                      int num_elements_u, int num_elements_v, bool elements_face_beam,
                      double steering_loss_cos_exponent, double orbit_height_m, double resource_utilisation,
                      bool ignore_interference, const DoubleArray& elevation_deg,
                      const DoubleArray& azimuth_deg) {
  check_same_shape(u_center, {v_center, EIRP_density_dBm_Hz});
  check_same_shape(elevation_deg, {azimuth_deg});
  if (u_center.size() == 0 || neighbours.ndim() != 2 || neighbours.shape(0) != u_center.size()) {
    throw std::invalid_argument("neighbours must be [beam, neighbour], with at least one beam");
  }
  const SatelliteBeams beams = {
      .u_center = as_span(u_center),
      .v_center = as_span(v_center),
      .EIRP_density_dBm_Hz = as_span(EIRP_density_dBm_Hz),
      .neighbours = as_span(neighbours),
      .num_elements_u = num_elements_u,
      .num_elements_v = num_elements_v,
      .elements_face_beam = elements_face_beam,
      .steering_loss_cos_exponent = steering_loss_cos_exponent,
  };
  py::array_t<std::int32_t> serving_beam(shape_of(elevation_deg));
  py::array_t<double> carrier(shape_of(elevation_deg));
  py::array_t<double> interference(shape_of(elevation_deg));
  const BeamSignals signals = {as_writable_span(serving_beam), as_writable_span(carrier),
                               as_writable_span(interference)};
  const InterferenceSettings interference_settings = {
      .resource_utilisation = resource_utilisation,
      .ignored = ignore_interference,
  };
  const std::span<const double> elevation = as_span(elevation_deg);
  const std::span<const double> azimuth = as_span(azimuth_deg);
  {
    py::gil_scoped_release release;
    compute_beam_signals(beams, orbit_height_m, interference_settings, elevation, azimuth, signals);
  }
  return py::dict("serving_beam"_a = serving_beam, "carrier_EIRP_density_dBm_Hz"_a = carrier,
                  "interference_EIRP_density_dBm_Hz"_a = interference);
}

py::dict link_budget(double frequency_Hz, double rx_gain_dBi, double noise_figure_dB, bool rx_steering_loss,
                     bool ignore_interference, const DoubleArray& carrier_EIRP_density_dBm_Hz,
                     const DoubleArray& interference_EIRP_density_dBm_Hz, const DoubleArray& slant_range_m,
                     const DoubleArray& elevation_deg, const DoubleArray& atmospheric_loss_dB,
                     const DoubleArray& sky_temperature_K) {
  check_same_shape(slant_range_m, {carrier_EIRP_density_dBm_Hz, interference_EIRP_density_dBm_Hz,
                                   elevation_deg, atmospheric_loss_dB, sky_temperature_K});
  const Receiver receiver = {
      .frequency_Hz = frequency_Hz,
      .gain_dBi = rx_gain_dBi,
      .noise_figure_dB = noise_figure_dB,
      .has_steering_loss = rx_steering_loss,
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
    compute_link_budget(receiver, ignore_interference, inputs, results);
  }
  return arrays;
}

py::array_t<std::int32_t> users_in_beam(const IndexArray& serving_satellite, const IndexArray& serving_beam) {
  check_same_shape(serving_beam, {serving_satellite});
  if (serving_beam.ndim() != 2) throw std::invalid_argument("the arrays must be [ue, time]");
  py::array_t<std::int32_t> users(shape_of(serving_beam));
  count_users_in_beam(as_span(serving_satellite), as_span(serving_beam), serving_beam.shape(0),
                      as_writable_span(users));
  return users;
}

py::array_t<double> throughput(const DoubleArray& SINR_dB, const IndexArray& users_sharing,
                               double bandwidth_Hz, double bandwidth_efficiency, double SINR_efficiency_dB) {
  check_same_shape(SINR_dB, {users_sharing});
  const SpectralEfficiency efficiency = {
      .bandwidth_efficiency = bandwidth_efficiency,
      .SINR_efficiency_dB = SINR_efficiency_dB,
  };
  py::array_t<double> throughput_bit_s(shape_of(SINR_dB));
  compute_throughput(as_span(SINR_dB), as_span(users_sharing), bandwidth_Hz, efficiency,
                     as_writable_span(throughput_bit_s));
  return throughput_bit_s;
}

}  // namespace

void register_link(py::module_& module) {
  module.def("beam_signals", &beam_signals, py::kw_only(), "u_center"_a, "v_center"_a,
             "EIRP_density_dBm_Hz"_a, "neighbours"_a, "num_elements_u"_a, "num_elements_v"_a,
             "elements_face_beam"_a, "steering_loss_cos_exponent"_a, "orbit_height_m"_a,
             "resource_utilisation"_a, "ignore_interference"_a, "elevation_deg"_a, "azimuth_deg"_a,
             "Serving beam, carrier and interference for each user and time (beam_gain.hpp).");
  module.def("link_budget", &link_budget, py::kw_only(), "frequency_Hz"_a, "rx_gain_dBi"_a,
             "noise_figure_dB"_a, "rx_steering_loss"_a, "ignore_interference"_a,
             "carrier_EIRP_density_dBm_Hz"_a, "interference_EIRP_density_dBm_Hz"_a, "slant_range_m"_a,
             "elevation_deg"_a, "atmospheric_loss_dB"_a, "sky_temperature_K"_a,
             "Losses, noise, SNR, SIR and SINR for each user and time (link_budget.hpp).");
  module.def("users_in_beam", &users_in_beam, "serving_satellite"_a, "serving_beam"_a,
             "Users that share the beam, for each user and time (throughput.hpp).");
  module.def("throughput", &throughput, py::kw_only(), "SINR_dB"_a, "users_sharing"_a, "bandwidth_Hz"_a,
             "bandwidth_efficiency"_a, "SINR_efficiency_dB"_a,
             "Throughput in bit/s for each user and time (throughput.hpp).");
}

}  // namespace walkersim

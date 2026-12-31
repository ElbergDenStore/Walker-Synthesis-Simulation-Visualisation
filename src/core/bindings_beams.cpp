// Python bindings for the beams of a satellite: machinery/beam_pattern.hpp.

#include <pybind11/pybind11.h>

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>
#include <vector>

#include "bindings_numpy.hpp"
#include "machinery/beam_pattern.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

std::vector<double> to_vector(const DoubleArray& array) {
  return {array.data(), array.data() + array.size()};
}

BeamPattern new_beam_pattern(const DoubleArray& u_center, const DoubleArray& v_center,
                             const DoubleArray& EIRP_density_dBm_Hz, const IndexArray& channel,
                             int num_elements_u, int num_elements_v, bool elements_face_beam,
                             double steering_loss_cos_exponent) {
  const py::ssize_t num_beams = u_center.size();
  if (num_beams == 0 || v_center.size() != num_beams || EIRP_density_dBm_Hz.size() != num_beams ||
      channel.size() != num_beams) {
    throw std::invalid_argument("the arrays must all be [beam], with at least one beam");
  }
  for (const DoubleArray* centers : {&u_center, &v_center}) {
    for (const double center : as_span(*centers)) {
      if (!std::isfinite(center)) {
        throw std::invalid_argument("a beam centre is " + std::to_string(center) + ", not a finite number");
      }
    }
  }
  const std::span<const std::int32_t> channels = as_span(channel);
  if (std::ranges::min(channels) < 0) throw std::invalid_argument("channels count from 0");
  return BeamPattern({
      .u_center = to_vector(u_center),
      .v_center = to_vector(v_center),
      .EIRP_density_dBm_Hz = to_vector(EIRP_density_dBm_Hz),
      .channel = {channels.begin(), channels.end()},
      .num_elements_u = num_elements_u,
      .num_elements_v = num_elements_v,
      .elements_face_beam = elements_face_beam,
      .steering_loss_cos_exponent = steering_loss_cos_exponent,
  });
}

}  // namespace

/// The methods work on arrays of any shape, which NumPy's rules bring to a common one.
void register_beams(py::module_& module) {
  py::class_<BeamPattern>(module, "BeamPattern",
                          "What the beams of one satellite radiate (beam_pattern.hpp).")
      .def(py::init(&new_beam_pattern), py::kw_only(), "u_center"_a, "v_center"_a, "EIRP_density_dBm_Hz"_a,
           "channel"_a, "num_elements_u"_a, "num_elements_v"_a, "elements_face_beam"_a,
           "steering_loss_cos_exponent"_a)
      .def(
          "nearest_beam",
          [](const BeamPattern& self, const DoubleArray& u, const DoubleArray& v) {
            return py::vectorize([&](double u, double v) { return self.nearest_beam({u, v}); })(u, v);
          },
          "u"_a, "v"_a, "The beam whose centre is nearest to each direction.")
      .def(
          "EIRP_density_mW_Hz",
          [](const BeamPattern& self, const IndexArray& beam, const DoubleArray& u, const DoubleArray& v) {
            check_indices("beam", beam, 0, self.num_beams());
            return py::vectorize([&](std::int32_t beam, double u, double v) {
              return self.EIRP_density_mW_Hz(beam, {u, v});
            })(beam, u, v);
          },
          "beam"_a, "u"_a, "v"_a, "What each of these beams radiates in each direction.")
      .def(
          "co_channel_EIRP_density_mW_Hz",
          [](const BeamPattern& self, const IndexArray& beam, const DoubleArray& u, const DoubleArray& v) {
            check_indices("beam", beam, 0, self.num_beams());
            return py::vectorize([&](std::int32_t beam, double u, double v) {
              return self.co_channel_EIRP_density_mW_Hz(beam, {u, v});
            })(beam, u, v);
          },
          "beam"_a, "u"_a, "v"_a,
          "What all beams on the channel of each of these beams radiate together in each direction.");
}

}  // namespace walkersim

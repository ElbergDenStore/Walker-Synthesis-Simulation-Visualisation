// Python binding for the atmospheric-loss lookup: physics/atmosphere.

#include <pybind11/pybind11.h>

#include <stdexcept>

#include "bindings_numpy.hpp"
#include "physics/atmosphere.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

/// The kernel trusts its sizes, so arrays that do not fit together are refused here.
void check_shapes(const AtmosphereTable& table, const DoubleArray& ue_latitude_deg,
                  const DoubleArray& ue_longitude_deg, const DoubleArray& elevation_deg) {
  const std::size_t num_values =
      table.latitude_deg.size() * table.longitude_deg.size() * table.elevation_deg.size();
  if (table.latitude_deg.size() < 2 || table.longitude_deg.size() < 2 || table.elevation_deg.size() < 2)
    throw std::invalid_argument("each axis of the table needs at least two points");
  if (table.attenuation_dB.size() != num_values || table.sky_temperature_K.size() != num_values)
    throw std::invalid_argument("the table's values must be [latitude, longitude, elevation]");
  if (elevation_deg.ndim() != 2 || elevation_deg.shape(0) != ue_latitude_deg.size() ||
      ue_longitude_deg.size() != ue_latitude_deg.size())
    throw std::invalid_argument("elevation must be [ue, time], with one latitude and longitude per UE");
}

py::tuple look_up_atmosphere_arrays(const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                                    const DoubleArray& elevation_deg, const DoubleArray& attenuation_dB,
                                    const DoubleArray& sky_temperature_K, const DoubleArray& ue_latitude_deg,
                                    const DoubleArray& ue_longitude_deg,
                                    const DoubleArray& ue_elevation_deg) {
  const AtmosphereTable table{as_span(latitude_deg), as_span(longitude_deg), as_span(elevation_deg),
                              as_span(attenuation_dB), as_span(sky_temperature_K)};
  check_shapes(table, ue_latitude_deg, ue_longitude_deg, ue_elevation_deg);

  py::array_t<double> attenuation({ue_elevation_deg.shape(0), ue_elevation_deg.shape(1)});
  py::array_t<double> sky_temperature({ue_elevation_deg.shape(0), ue_elevation_deg.shape(1)});
  const std::size_t num_cells = ue_elevation_deg.size();
  look_up_atmosphere(table, as_span(ue_latitude_deg), as_span(ue_longitude_deg), as_span(ue_elevation_deg),
                     {attenuation.mutable_data(), num_cells}, {sky_temperature.mutable_data(), num_cells});
  return py::make_tuple(attenuation, sky_temperature);
}

}  // namespace

void register_atmosphere(py::module_& module) {
  module.def("look_up_atmosphere", &look_up_atmosphere_arrays, "latitude_deg"_a, "longitude_deg"_a,
             "elevation_deg"_a, "attenuation_dB"_a, "sky_temperature_K"_a, "ue_latitude_deg"_a,
             "ue_longitude_deg"_a, "ue_elevation_deg"_a,
             "Attenuation in dB and sky temperature in K, both [ue, time], interpolated from a table.");
}

}  // namespace walkersim

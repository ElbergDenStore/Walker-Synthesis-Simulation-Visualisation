// Python bindings for backhaul: ground stations and inter-satellite links.

#include "bindings_backhaul.hpp"

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <algorithm>
#include <stdexcept>
#include <string>
#include <vector>

#include "bindings_numpy.hpp"
#include "physics/backhaul.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace walkersim {

namespace {

std::vector<GroundStation> ground_stations(const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                                           const DoubleArray& height_m,
                                           const DoubleArray& min_elevation_deg) {
  const py::ssize_t num_stations = latitude_deg.size();
  for (const DoubleArray* values : {&latitude_deg, &longitude_deg, &height_m, &min_elevation_deg}) {
    if (values->ndim() != 1 || values->size() != num_stations) {
      throw std::invalid_argument("the arrays of the ground stations must be [station], of the same length");
    }
  }
  std::vector<GroundStation> stations;
  for (py::ssize_t i = 0; i < num_stations; ++i) {
    stations.push_back(
        {ground_user(latitude_deg.at(i), longitude_deg.at(i), height_m.at(i)), min_elevation_deg.at(i)});
  }
  return stations;
}

std::vector<SatellitePair> satellite_pairs(const IndexArray& pairs) {
  if (pairs.ndim() != 2 || pairs.shape(1) != 2) {
    throw std::invalid_argument("links must be [link, 2]; to give no links, use np.empty((0, 2))");
  }
  std::vector<SatellitePair> result;
  for (py::ssize_t link = 0; link < pairs.shape(0); ++link) {
    result.push_back({pairs.at(link, 0), pairs.at(link, 1)});
  }
  return result;
}

py::array_t<std::int32_t> to_numpy(const std::vector<SatellitePair>& links) {
  py::array_t<std::int32_t> array({static_cast<py::ssize_t>(links.size()), py::ssize_t{2}});
  auto rows = array.mutable_unchecked<2>();
  for (std::size_t link = 0; link < links.size(); ++link) {
    rows(link, 0) = links[link].first;
    rows(link, 1) = links[link].second;
  }
  return array;
}

py::array_t<bool> to_flags(const std::vector<std::uint8_t>& values) {
  py::array_t<bool> flags(static_cast<py::ssize_t>(values.size()));
  std::ranges::copy(values, flags.mutable_data());
  return flags;
}

}  // namespace

void check_links_exist(const Backhaul& backhaul, std::size_t num_sats) {
  for (const SatellitePair& pair : backhaul.possible_links) {
    const std::int32_t satellite = std::max(pair.first, pair.second);
    if (static_cast<std::size_t>(satellite) >= num_sats) {
      throw std::invalid_argument("the backhaul has a link to satellite " + std::to_string(satellite) +
                                  ", but the constellation has " + std::to_string(num_sats) +
                                  " satellites, counted from 0");
    }
  }
}

void register_backhaul(py::module_& module) {
  py::class_<Backhaul>(module, "Backhaul", "How satellites reach the ground network.")
      .def(
          py::init([](const DoubleArray& latitude_deg, const DoubleArray& longitude_deg,
                      const DoubleArray& height_m, const DoubleArray& min_elevation_deg,
                      const py::object& possible_links, double min_grazing_altitude_m, double max_range_m,
                      std::int32_t max_num_hops) {
            return Backhaul{
                .stations = ground_stations(latitude_deg, longitude_deg, height_m, min_elevation_deg),
                .possible_links = satellite_pairs(index_array("possible_links", possible_links, 0, NO_LIMIT)),
                .link_limits = {.min_grazing_altitude_m = min_grazing_altitude_m, .max_range_m = max_range_m},
                .max_num_hops = max_num_hops,
            };
          }),
          py::kw_only(), "latitude_deg"_a, "longitude_deg"_a, "height_m"_a, "min_elevation_deg"_a,
          "possible_links"_a, "min_grazing_altitude_m"_a, "max_range_m"_a, "max_num_hops"_a)
      .def_property_readonly("possible_links",
                             [](const Backhaul& self) { return to_numpy(self.possible_links); });

  // Each step for the satellites [satellite, xyz] at one moment.
  module.def(
      "satellites_seen_by_stations",
      [](const DoubleArray& satellites_m, const Backhaul& backhaul) {
        const SatelliteCoordinates satellites(satellites_m);
        return to_flags(satellites_seen_by_stations(satellites.positions(), backhaul.stations));
      },
      "satellites_m"_a, "backhaul"_a, "Whether a ground station sees each satellite, [satellite].");
  module.def(
      "existing_links",
      [](const DoubleArray& satellites_m, const Backhaul& backhaul) {
        const SatelliteCoordinates satellites(satellites_m);
        check_links_exist(backhaul, satellites.positions().x_m.size());
        return to_numpy(
            existing_links(satellites.positions(), backhaul.possible_links, backhaul.link_limits));
      },
      "satellites_m"_a, "backhaul"_a, "The possible links that exist, [link, 2].");
  module.def(
      "hops_to_gateway",
      [](const py::object& links, const std::vector<bool>& is_gateway, std::int32_t max_num_hops) {
        const std::vector<SatellitePair> pairs =
            satellite_pairs(index_array("links", links, 0, is_gateway.size()));
        const std::vector<std::uint8_t> gateways(is_gateway.begin(), is_gateway.end());
        return hops_to_gateway(pairs, gateways, max_num_hops);
      },
      "links"_a, "is_gateway"_a, "max_num_hops"_a,
      "Links between each satellite and the nearest gateway, or -1, [satellite].");
  module.def(
      "satellites_with_backhaul",
      [](const DoubleArray& satellites_m, const Backhaul& backhaul) {
        const SatelliteCoordinates satellites(satellites_m);
        check_links_exist(backhaul, satellites.positions().x_m.size());
        return to_flags(satellites_with_backhaul(satellites.positions(), backhaul));
      },
      "satellites_m"_a, "backhaul"_a, "Whether each satellite reaches a ground station, [satellite].");
}

}  // namespace walkersim

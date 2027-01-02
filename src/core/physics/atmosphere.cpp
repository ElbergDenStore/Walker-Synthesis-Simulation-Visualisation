#include "physics/atmosphere.hpp"

#include <algorithm>
#include <cstddef>

namespace walkersim {

namespace {

/// Where a coordinate lies on an axis: between points `lower` and `lower + 1`, `fraction` of the way up.
struct AxisPosition {
  std::size_t lower;
  double fraction;
};

AxisPosition locate(std::span<const double> axis, double coordinate) {
  // Written so that NaN, for which every comparison is false, ends up at the first point.
  if (!(coordinate > axis.front())) return {0, 0.0};
  if (coordinate >= axis.back()) return {axis.size() - 2, 1.0};

  const auto upper = std::upper_bound(axis.begin(), axis.end(), coordinate);
  const std::size_t lower = (upper - axis.begin()) - 1;
  return {lower, (coordinate - axis[lower]) / (axis[lower + 1] - axis[lower])};
}

/// Linear interpolation: `lower_value` at fraction 0, `upper_value` at fraction 1.
double between(double lower_value, double upper_value, double fraction) {
  return (1.0 - fraction) * lower_value + fraction * upper_value;
}

/// Interpolates one table quantity along elevation, then longitude, then latitude.
double interpolate(const AtmosphereTable& table, std::span<const double> values, AxisPosition latitude,
                   AxisPosition longitude, AxisPosition elevation) {
  const std::size_t num_longitudes = table.longitude_deg.size();
  const std::size_t num_elevations = table.elevation_deg.size();
  const auto along_elevation = [&](std::size_t latitude_index, std::size_t longitude_index) {
    const std::size_t site = (latitude_index * num_longitudes + longitude_index) * num_elevations;
    const std::size_t lower = site + elevation.lower;
    return between(values[lower], values[lower + 1], elevation.fraction);
  };

  // The four grid points around the user.
  const std::size_t south = latitude.lower;
  const std::size_t west = longitude.lower;
  const double south_west = along_elevation(south, west);
  const double south_east = along_elevation(south, west + 1);
  const double north_west = along_elevation(south + 1, west);
  const double north_east = along_elevation(south + 1, west + 1);

  const double at_south = between(south_west, south_east, longitude.fraction);
  const double at_north = between(north_west, north_east, longitude.fraction);
  return between(at_south, at_north, latitude.fraction);
}

}  // namespace

void look_up_atmosphere(const AtmosphereTable& table, std::span<const double> ue_latitude_deg,
                        std::span<const double> ue_longitude_deg, std::span<const double> elevation_deg,
                        std::span<double> attenuation_dB, std::span<double> sky_temperature_K) {
  const std::size_t num_ues = ue_latitude_deg.size();
  const std::size_t num_times = num_ues == 0 ? 0 : elevation_deg.size() / num_ues;

  for (std::size_t ue = 0; ue < num_ues; ++ue) {
    const AxisPosition latitude = locate(table.latitude_deg, ue_latitude_deg[ue]);
    const AxisPosition longitude = locate(table.longitude_deg, ue_longitude_deg[ue]);
    for (std::size_t time = 0; time < num_times; ++time) {
      const std::size_t cell = ue * num_times + time;
      const AxisPosition elevation = locate(table.elevation_deg, elevation_deg[cell]);
      attenuation_dB[cell] = interpolate(table, table.attenuation_dB, latitude, longitude, elevation);
      sky_temperature_K[cell] = interpolate(table, table.sky_temperature_K, latitude, longitude, elevation);
    }
  }
}

}  // namespace walkersim

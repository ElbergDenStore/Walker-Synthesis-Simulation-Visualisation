#include "physics/geodesy.hpp"

#include <cmath>

#include "physics/constants.hpp"

namespace walkersim {

namespace {

/// Squared first eccentricity of the ellipsoid.
constexpr double ECCENTRICITY_SQUARED = EARTH_FLATTENING * (2 - EARTH_FLATTENING);

}  // namespace

Vector3 geodetic_to_ecef(const GeodeticPosition& position) {
  const double latitude = position.latitude_deg * RADIANS_PER_DEGREE;
  const double longitude = position.longitude_deg * RADIANS_PER_DEGREE;

  // Length of the vertical from the ellipsoid down to the polar axis.
  const double normal_m = EARTH_EQUATORIAL_RADIUS_m /
                          std::sqrt(1 - ECCENTRICITY_SQUARED * std::sin(latitude) * std::sin(latitude));

  const double distance_from_axis_m = (normal_m + position.height_m) * std::cos(latitude);
  return {
      distance_from_axis_m * std::cos(longitude),
      distance_from_axis_m * std::sin(longitude),
      (normal_m * (1 - ECCENTRICITY_SQUARED) + position.height_m) * std::sin(latitude),
  };
}

GeodeticPosition ecef_to_geodetic(const Vector3& position_m) {
  const auto [x, y, z] = position_m;
  const double a = EARTH_EQUATORIAL_RADIUS_m;
  const double b = EARTH_POLAR_RADIUS_m;
  const double distance_from_axis_m = std::hypot(x, y);

  // Bowring (1976) improves a guess of the reduced latitude, the angle that describes the ellipse as
  // (a cos, b sin). Each round gains several digits; the third reaches rounding error.
  double reduced_latitude = std::atan2(a * z, b * distance_from_axis_m);
  double latitude = 0;
  for (int round = 0; round < 3; ++round) {
    const double sine = std::sin(reduced_latitude);
    const double cosine = std::cos(reduced_latitude);
    latitude = std::atan2(z + (a * a - b * b) / b * sine * sine * sine,
                          distance_from_axis_m - (a * a - b * b) / a * cosine * cosine * cosine);
    reduced_latitude = std::atan2(b * std::sin(latitude), a * std::cos(latitude));
  }

  // The position projected on the vertical, minus the same for the point of the ellipsoid below it.
  const double sine = std::sin(latitude);
  const double height_m = distance_from_axis_m * std::cos(latitude) + z * sine -
                          a * std::sqrt(1 - ECCENTRICITY_SQUARED * sine * sine);

  return {latitude / RADIANS_PER_DEGREE, std::atan2(y, x) / RADIANS_PER_DEGREE, height_m};
}

}  // namespace walkersim

#pragma once

#include <limits>
#include <span>

#include "physics/vectors.hpp"

/// Which satellites a user on the ground can see at one moment, and which of them serves it.
///
/// A satellite is visible at or above the minimum elevation, the angle above the user's horizon. The horizon
/// is perpendicular to the vertical of the WGS84 ellipsoid, not to the direction from the Earth's centre;
/// the two differ by up to 0.19 degrees. The nearest visible satellite serves the user.
namespace walkersim {

/// A place on the ground and its local axes, all in Earth-fixed coordinates.
struct GroundUser {
  Vector3 position_m;
  Vector3 east;  ///< unit vectors
  Vector3 north;
  Vector3 up;
};

/// A user at height 0 on the ellipsoid. The latitude is geodetic.
GroundUser ground_user(double latitude_deg, double longitude_deg);

/// Earth-fixed positions of all satellites at one time: one array per coordinate, so that the compiler can
/// handle several satellites per instruction.
struct SatellitePositions {
  std::span<const double> x_m;
  std::span<const double> y_m;
  std::span<const double> z_m;
};

/// How many satellites the user sees.
int count_visible(const SatellitePositions& satellites, const GroundUser& user, double min_elevation_deg);

/// What a user sees at one time. Without a visible satellite, the last three are NaN.
struct ServingSatellite {
  int num_visible = 0;
  int satellite = -1;  ///< index from 0 of the nearest visible one, -1 if there is none
  double slant_range_m = std::numeric_limits<double>::quiet_NaN();
  double elevation_deg = std::numeric_limits<double>::quiet_NaN();
  double azimuth_deg = std::numeric_limits<double>::quiet_NaN();  ///< from north over east, 0 to 360
};

/// The number of visible satellites, and where the nearest of them stands. Of equally near ones, the first.
ServingSatellite find_serving_satellite(const SatellitePositions& satellites, const GroundUser& user,
                                        double min_elevation_deg);

}  // namespace walkersim

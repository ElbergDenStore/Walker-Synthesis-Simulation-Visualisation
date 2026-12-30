#pragma once

#include "physics/vectors.hpp"

/// Conversion between geodetic coordinates on the WGS84 ellipsoid and Earth-fixed x, y, z (ECEF).
namespace walkersim {

struct GeodeticPosition {
  double latitude_deg;   ///< angle between the equator and the vertical (not the direction from the centre)
  double longitude_deg;  ///< -180 to 180
  double height_m;       ///< above the ellipsoid
};

/// Earth-fixed position in metres, by the textbook formula with the radius of curvature N (MATLAB's
/// lla2ecef).
Vector3 geodetic_to_ecef(const GeodeticPosition& position);

/// The inverse (MATLAB's ecef2lla), by Bowring's (1976) iteration. For any point except near the Earth's
/// centre.
GeodeticPosition ecef_to_geodetic(const Vector3& position_m);

}  // namespace walkersim

#include "propagation/sgp4_mean_elements.hpp"

#include <cmath>

#include "physics/vectors.hpp"
#include "propagation/teme.hpp"

namespace walkersim {

namespace {

/// The angles that place a satellite on a circular orbit, in some inertial axes.
struct OrbitAngles {
  double inclination_rad;
  double ascending_node_rad;
  double argument_of_latitude_rad;
};

/// The same as two unit vectors. Unlike angles, vectors can be turned into other axes by a matrix.
struct OrbitVectors {
  Vector3 to_satellite;  ///< from the Earth's centre
  Vector3 normal;        ///< of the orbital plane
};

/// The axes that an orbital plane has, as unit vectors.
struct PlaneAxes {
  Vector3 to_node;           ///< the ascending node, where the satellite crosses the equator northward
  Vector3 to_quarter_orbit;  ///< where it is a quarter of an orbit later
  Vector3 normal;            ///< completes the right-handed set
};

PlaneAxes plane_axes(double inclination_rad, double ascending_node_rad) {
  const double cos_node = std::cos(ascending_node_rad);
  const double sin_node = std::sin(ascending_node_rad);
  const double cos_inclination = std::cos(inclination_rad);
  const double sin_inclination = std::sin(inclination_rad);
  return {
      .to_node = {cos_node, sin_node, 0},
      .to_quarter_orbit = {-cos_inclination * sin_node, cos_inclination * cos_node, sin_inclination},
      .normal = {sin_inclination * sin_node, -sin_inclination * cos_node, cos_inclination},
  };
}

OrbitVectors to_vectors(const OrbitAngles& orbit) {
  const PlaneAxes plane = plane_axes(orbit.inclination_rad, orbit.ascending_node_rad);
  return {
      .to_satellite = add(scale(std::cos(orbit.argument_of_latitude_rad), plane.to_node),
                          scale(std::sin(orbit.argument_of_latitude_rad), plane.to_quarter_orbit)),
      .normal = plane.normal,
  };
}

/// The inverse of `to_vectors`.
OrbitAngles to_angles(const OrbitVectors& orbit) {
  const Vector3& normal = orbit.normal;
  const double inclination_rad = std::atan2(std::hypot(normal[0], normal[1]), normal[2]);
  const double ascending_node_rad = std::atan2(normal[0], -normal[1]);
  const PlaneAxes plane = plane_axes(inclination_rad, ascending_node_rad);
  return {
      .inclination_rad = inclination_rad,
      .ascending_node_rad = ascending_node_rad,
      .argument_of_latitude_rad =
          std::atan2(dot(orbit.to_satellite, plane.to_quarter_orbit), dot(orbit.to_satellite, plane.to_node)),
  };
}

/// From the inertial axes of an Earth frame to TEME, both at the epoch, by way of the Earth-fixed axes that
/// they share. The transpose of a rotation turns the other way.
Matrix3 inertial_to_teme(const EarthFrame& earth_frame, const UtcEpoch& epoch) {
  const Matrix3 ecef_to_teme = transpose(teme_to_ecef(epoch, 0));
  return multiply(ecef_to_teme, inertial_to_ecef(earth_frame, 0));
}

}  // namespace

std::vector<Sgp4MeanElements> sgp4_mean_elements(const std::vector<CircularOrbit>& orbits,
                                                 const UtcEpoch& epoch, const EarthFrame& earth_frame) {
  const Matrix3 rotation = inertial_to_teme(earth_frame, epoch);
  std::vector<Sgp4MeanElements> elements;
  for (const CircularOrbit& orbit : orbits) {
    const OrbitVectors given =
        to_vectors({orbit.inclination_rad, orbit.ascending_node_rad, orbit.argument_of_latitude_rad});
    const OrbitAngles in_teme =
        to_angles({multiply(rotation, given.to_satellite), multiply(rotation, given.normal)});
    elements.push_back({
        .mean_motion_rad_s = mean_motion_rad_s(orbit),
        .eccentricity = 0,
        .inclination_rad = in_teme.inclination_rad,
        .ascending_node_rad = in_teme.ascending_node_rad,
        // The perigee is at the satellite, so nothing is left for the angle from perigee to satellite.
        .argument_of_perigee_rad = in_teme.argument_of_latitude_rad,
        .mean_anomaly_rad = 0,
    });
  }
  return elements;
}

}  // namespace walkersim

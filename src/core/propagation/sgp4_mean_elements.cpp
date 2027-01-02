#include "propagation/sgp4_mean_elements.hpp"

#include <cmath>

#include "physics/vectors.hpp"
#include "propagation/teme.hpp"

// The orbits are given in the axes of an Earth frame, and SGP4 wants its elements in TEME, whose axes are
// turned against those by a small rotation. Angles cannot be multiplied by a rotation matrix, but vectors
// can. So each orbit goes from angles to two vectors (`to_vectors`), these are turned (`inertial_to_teme`),
// and the angles in TEME are read off them (`to_angles`). The other elements do not depend on the axes.

namespace walkersim {

namespace {

/// The angles that place a satellite on a circular orbit, in some inertial axes.
struct OrbitAngles {
  double inclination_rad;
  double ascending_node_rad;
  double argument_of_latitude_rad;
};

/// The same as two unit vectors.
struct OrbitVectors {
  Vector3 to_satellite;  ///< from the Earth's centre
  Vector3 normal;        ///< of the orbital plane
};

OrbitVectors to_vectors(const OrbitAngles& orbit) {
  const OrbitAxes axes = orbit_axes(1, orbit.inclination_rad, orbit.ascending_node_rad);
  return {
      .to_satellite = add(scale(std::cos(orbit.argument_of_latitude_rad), axes.to_ascending_node),
                          scale(std::sin(orbit.argument_of_latitude_rad), axes.to_quarter_orbit)),
      .normal = axes.normal,
  };
}

/// The inverse of `to_vectors`. The normal is (sin i sin W, -sin i cos W, cos i) for an inclination i and an
/// ascending node at W, which gives both. The angle to the satellite is then measured from the node.
OrbitAngles to_angles(const OrbitVectors& orbit) {
  const Vector3& normal = orbit.normal;
  const double inclination_rad = std::atan2(std::hypot(normal[0], normal[1]), normal[2]);
  const double ascending_node_rad = std::atan2(normal[0], -normal[1]);
  const OrbitAxes axes = orbit_axes(1, inclination_rad, ascending_node_rad);
  return {
      .inclination_rad = inclination_rad,
      .ascending_node_rad = ascending_node_rad,
      .argument_of_latitude_rad = std::atan2(dot(orbit.to_satellite, axes.to_quarter_orbit),
                                             dot(orbit.to_satellite, axes.to_ascending_node)),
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

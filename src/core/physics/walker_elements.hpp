#pragma once

#include <vector>

#include "physics/vectors.hpp"

/// Where the satellites of a Walker constellation are at the epoch, as orbital elements.
///
/// Satellites are numbered plane by plane: satellite `plane * sats_per_plane + slot`, both counted from 0.
/// Plane 0 has its ascending node on the inertial x axis, and its slot 0 is at that node.
namespace walkersim {

/// A circular orbit and the satellite's place on it at the epoch.
struct CircularOrbit {
  double radius_m;                  ///< from the Earth's centre
  double inclination_rad;           ///< between the orbit and the equator
  double ascending_node_rad;        ///< right ascension of the ascending node
  double argument_of_latitude_rad;  ///< angle from the ascending node to the satellite, along the orbit
};

/// Angular speed of the satellite along its orbit, by Kepler's third law: sqrt(mu / r^3).
double mean_motion_rad_s(const CircularOrbit& orbit);

/// The axes of a circular orbit: vectors from the Earth's centre, each as long as the orbit's radius, in the
/// inertial axes to which the inclination and the node refer. A satellite with the argument of latitude a is
/// at cos(a) * to_ascending_node + sin(a) * to_quarter_orbit.
struct OrbitAxes {
  Vector3 to_ascending_node;  ///< to where the satellite crosses the equator northward
  Vector3 to_quarter_orbit;   ///< to where it is a quarter of an orbit later
  Vector3 normal;             ///< perpendicular to the orbital plane; completes the right-handed set
};

/// The axes in the unit of `radius`; a radius of 1 gives unit vectors.
OrbitAxes orbit_axes(double radius, double inclination_rad, double ascending_node_rad);

/// Walker Delta i:T/P/F: ascending nodes spread evenly over 360 degrees.
struct WalkerDelta {
  double orbit_height_m;  ///< above the equatorial radius
  double inclination_deg;
  int num_planes;      ///< P
  int sats_per_plane;  ///< T / P
  int phasing;         ///< F: from one plane to the next, satellites are F * 360/T degrees further along
};

/// Walker Star: ascending nodes spread over roughly 180 degrees, so that neighbouring planes move the same
/// way except at the seam, where the first and the last plane move in opposite directions.
struct WalkerStar {
  double orbit_height_m;  ///< above the equatorial radius
  double inclination_deg;
  int num_planes;
  int sats_per_plane;
  double seam_ratio;  ///< plane spacing at the seam divided by the spacing between the other planes
};

/// The orbit of every satellite.
std::vector<CircularOrbit> walker_delta_orbits(const WalkerDelta& constellation);

/// The orbit of every satellite. Each plane is shifted by half the spacing between satellites against the one
/// before, like bricks in a wall. How wide the seam may be is a matter of design:
/// src/walkersim/geometry/plane_spacing.py.
std::vector<CircularOrbit> walker_star_orbits(const WalkerStar& constellation);

}  // namespace walkersim

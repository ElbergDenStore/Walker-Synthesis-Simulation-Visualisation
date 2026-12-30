#pragma once

#include <vector>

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
  double min_elevation_deg;  ///< lowest elevation at which a user is served; sets the width of the seam
  double min_latitude_deg;   ///< latitude at which the coverage must close; sets the Earth radius used
};

std::vector<CircularOrbit> walker_delta_orbits(const WalkerDelta& constellation);

/// Every second plane is shifted by half the spacing between satellites, like bricks in a wall.
std::vector<CircularOrbit> walker_star_orbits(const WalkerStar& constellation);

/// Plane spacing at the seam divided by the spacing between the other planes.
///
/// The satellites of a plane cover an unbroken street of half-width `street`; one satellite reaches out to
/// `reach` (both as angles at the Earth's centre). Planes that move together keep their satellites staggered,
/// so a bulge meets a gap and they can be `street + reach` apart. At the seam the stagger is not kept, and
/// only `2 * street` is safe.
double walker_star_seam_ratio(const WalkerStar& constellation);

}  // namespace walkersim

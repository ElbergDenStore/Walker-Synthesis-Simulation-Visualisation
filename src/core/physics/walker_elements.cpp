#include "physics/walker_elements.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>

#include "physics/constants.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

/// What differs between the kinds of Walker constellation.
struct PlaneLayout {
  int num_planes;
  int sats_per_plane;
  double node_spacing_rad;  ///< between the ascending nodes of neighbouring planes
  double plane_shift_rad;   ///< how much further along its orbit a satellite is than in the plane before
};

std::vector<CircularOrbit> place_satellites(const PlaneLayout& layout, double orbit_height_m,
                                            double inclination_deg) {
  const double slot_spacing_rad = 2 * pi / layout.sats_per_plane;
  std::vector<CircularOrbit> orbits;
  for (int plane = 0; plane < layout.num_planes; ++plane) {
    for (int slot = 0; slot < layout.sats_per_plane; ++slot) {
      orbits.push_back({
          .radius_m = EARTH_RADIUS_EQUATOR_m + orbit_height_m,
          .inclination_rad = inclination_deg * RADIANS_PER_DEGREE,
          .ascending_node_rad = plane * layout.node_spacing_rad,
          .argument_of_latitude_rad = slot * slot_spacing_rad + plane * layout.plane_shift_rad,
      });
    }
  }
  return orbits;
}

/// Distance from the Earth's centre to the WGS84 ellipsoid at a geodetic latitude, equation (5) of the paper.
double earth_radius_m(double latitude_rad) {
  const double a = EARTH_RADIUS_EQUATOR_m;
  const double b = EARTH_RADIUS_POLE_m;
  const double a_cos = a * std::cos(latitude_rad);
  const double b_sin = b * std::sin(latitude_rad);
  return std::hypot(a * a_cos, b * b_sin) / std::hypot(a_cos, b_sin);
}

/// Angle between neighbouring ascending nodes: P - 1 ordinary gaps and one seam fill 180 degrees.
double walker_star_node_spacing_rad(const WalkerStar& constellation) {
  if (constellation.num_planes == 1) return 0;
  return pi / (constellation.num_planes - 1 + walker_star_seam_ratio(constellation));
}

}  // namespace

double mean_motion_rad_s(const CircularOrbit& orbit) {
  const double r = orbit.radius_m;
  return std::sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / (r * r * r));
}

std::vector<CircularOrbit> walker_delta_orbits(const WalkerDelta& constellation) {
  const int num_sats = constellation.num_planes * constellation.sats_per_plane;
  const PlaneLayout layout = {
      .num_planes = constellation.num_planes,
      .sats_per_plane = constellation.sats_per_plane,
      .node_spacing_rad = 2 * pi / constellation.num_planes,
      .plane_shift_rad = constellation.phasing * 2 * pi / num_sats,
  };
  return place_satellites(layout, constellation.orbit_height_m, constellation.inclination_deg);
}

std::vector<CircularOrbit> walker_star_orbits(const WalkerStar& constellation) {
  const PlaneLayout layout = {
      .num_planes = constellation.num_planes,
      .sats_per_plane = constellation.sats_per_plane,
      .node_spacing_rad = walker_star_node_spacing_rad(constellation),
      .plane_shift_rad = pi / constellation.sats_per_plane,
  };
  return place_satellites(layout, constellation.orbit_height_m, constellation.inclination_deg);
}

double walker_star_seam_ratio(const WalkerStar& constellation) {
  const double orbit_radius_m = EARTH_RADIUS_EQUATOR_m + constellation.orbit_height_m;
  const double ground_radius_m = earth_radius_m(constellation.min_latitude_deg * RADIANS_PER_DEGREE);
  const double min_elevation_rad = constellation.min_elevation_deg * RADIANS_PER_DEGREE;

  // Triangle of Earth's centre, satellite and a user who sees it at the minimum elevation.
  const double angle_at_satellite_rad =
      std::asin(ground_radius_m / orbit_radius_m * std::cos(min_elevation_rad));
  const double reach_rad = pi / 2 - min_elevation_rad - angle_at_satellite_rad;

  // Half-way between two satellites of a plane the street is narrowest. If they are too far apart for their
  // coverage to meet, there is no street and its width is 0.
  const double half_slot_rad = pi / constellation.sats_per_plane;
  const double street_rad = std::acos(std::min(1.0, std::cos(reach_rad) / std::cos(half_slot_rad)));

  return 2 * street_rad / (street_rad + reach_rad);
}

}  // namespace walkersim

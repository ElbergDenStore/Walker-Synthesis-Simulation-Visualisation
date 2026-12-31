#include "physics/walker_elements.hpp"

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

/// Angle between neighbouring ascending nodes: P - 1 ordinary gaps and one seam fill 180 degrees.
double walker_star_node_spacing_rad(const WalkerStar& constellation) {
  if (constellation.num_planes == 1) return 0;
  return pi / (constellation.num_planes - 1 + constellation.seam_ratio);
}

}  // namespace

double mean_motion_rad_s(const CircularOrbit& orbit) {
  const double r = orbit.radius_m;
  return std::sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / (r * r * r));
}

OrbitAxes orbit_axes(double radius, double inclination_rad, double ascending_node_rad) {
  const double r = radius;
  const double cos_node = std::cos(ascending_node_rad);
  const double sin_node = std::sin(ascending_node_rad);
  const double cos_inclination = std::cos(inclination_rad);
  const double sin_inclination = std::sin(inclination_rad);
  return {
      .to_ascending_node = {r * cos_node, r * sin_node, 0},
      .to_quarter_orbit = {-r * cos_inclination * sin_node, r * cos_inclination * cos_node,
                           r * sin_inclination},
      .normal = {r * sin_inclination * sin_node, -r * sin_inclination * cos_node, r * cos_inclination},
  };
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

}  // namespace walkersim

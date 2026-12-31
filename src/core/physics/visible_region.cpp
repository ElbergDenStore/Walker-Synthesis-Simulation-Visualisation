#include "physics/visible_region.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>

#include "physics/constants.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

/// A unit vector from the Earth's centre towards the middle of the users. It need not be the exact middle:
/// any direction is right together with the angle to the user furthest from it.
Vector3 middle_of(std::span<const GroundUser> users) {
  Vector3 sum = {0, 0, 0};
  for (const GroundUser& user : users) sum = add(sum, unit(user.position_m));
  const bool users_cancel_out = dot(sum, sum) == 0;
  return users_cancel_out ? Vector3{0, 0, 1} : unit(sum);
}

/// The angle at the Earth's centre between `middle` and the user furthest from it.
double largest_angle_rad(std::span<const GroundUser> users, const Vector3& middle) {
  double smallest_cosine = 1;
  for (const GroundUser& user : users) {
    smallest_cosine = std::min(smallest_cosine, dot(middle, unit(user.position_m)));
  }
  return std::acos(std::max(smallest_cosine, -1.0));
}

/// The largest angle at the Earth's centre between a user and a satellite that this user sees, if the
/// satellite is at most `distance_m` from the centre.
double reach_rad(double min_elevation_deg, double distance_m) {
  // Elevations are measured from the vertical of the ellipsoid, which is at most 0.1925 degrees from the
  // direction away from the Earth's centre. Measured from that, a visible satellite can stand this low:
  constexpr double LARGEST_TILT_OF_VERTICAL_deg = 0.2;
  const double elevation_rad = (min_elevation_deg - LARGEST_TILT_OF_VERTICAL_deg) * RADIANS_PER_DEGREE;

  // The law of sines in the triangle of Earth's centre, user and satellite. The angle at the centre is
  // largest for a user at a pole, the place on the ground nearest to the centre.
  const double sine_at_satellite = EARTH_RADIUS_POLE_m * std::cos(elevation_rad) / distance_m;
  return pi / 2 - elevation_rad - std::asin(std::min(sine_at_satellite, 1.0));
}

}  // namespace

SpaceAbovePlane space_visible_from(std::span<const GroundUser> users, double min_elevation_deg,
                                   const DistanceRange& satellite_distance) {
  const Vector3 middle = middle_of(users);
  // From the middle to the furthest user, and from there to the furthest satellite this user can see.
  const double angle_rad =
      largest_angle_rad(users, middle) + reach_rad(min_elevation_deg, satellite_distance.largest_m);
  const double cosine = std::cos(std::min(angle_rad, pi));

  // A satellite at that angle has the height distance * cosine. If the cosine is negative, the furthest
  // satellite is the lowest.
  return {middle, std::min(satellite_distance.smallest_m * cosine, satellite_distance.largest_m * cosine)};
}

}  // namespace walkersim

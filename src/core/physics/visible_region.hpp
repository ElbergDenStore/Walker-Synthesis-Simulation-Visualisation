#pragma once

#include <span>

#include "physics/visibility.hpp"

/// Where in space a satellite must be for at least one of a group of users to see it.
///
/// Users who stand close together see the same few satellites. All satellites that any of them can see are
/// above one plane, which cuts off the part of space over the group like the lid of a sphere. Whoever wants
/// to know what each user sees need only ask about the satellites above the plane. Some of those are visible
/// to no user of the group, but one below the plane never is visible to any.
namespace walkersim {

/// The points whose component along `up` is at least `height_m`, all in Earth-fixed coordinates.
struct SpaceAbovePlane {
  Vector3 up;       ///< unit vector from the Earth's centre
  double height_m;  ///< above the Earth's centre; negative if the plane passes on its other side
};

/// How far satellites are from the Earth's centre.
struct DistanceRange {
  double smallest_m;
  double largest_m;
};

/// The space in which satellites can be visible to these users, who stand on the ground.
///
/// It is a little too large on purpose. For one user and satellites at 1000 km, the plane is at least 2.5 km
/// too low at an elevation limit of 20 degrees, 40 m at 80 degrees and 8 cm at 90 degrees; at 300 km it is
/// 640 m, 7 m and 1.3 cm. That covers the rounding. The largest error is the angle between users less than
/// half a metre apart, which can be lost altogether: the cosine of so small an angle rounds to 1. It puts the
/// plane too high by up to 10 cm at 20 degrees and 0.2 mm at 90 degrees.
///
/// Users far apart have a large space: with users all over the Earth, everything is in it.
SpaceAbovePlane space_visible_from(std::span<const GroundUser> users, double min_elevation_deg,
                                   const DistanceRange& satellite_distance);

}  // namespace walkersim

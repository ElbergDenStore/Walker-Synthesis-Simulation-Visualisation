#pragma once

#include <variant>

#include "physics/vectors.hpp"
#include "propagation/utc_epoch.hpp"

/// The axes in which orbits are given, and how the Earth turns in them: from inertial to Earth-fixed (ECEF)
/// coordinates.
///
/// To add a model: a struct with the numbers it needs, an overload of `inertial_to_ecef`, its place in
/// `EarthFrame`, and its name in `EARTH_FRAMES` (src/walkersim/propagation.py).
namespace walkersim {

/// The Earth turns about the inertial z axis at a constant rate, and nothing else moves. So z is the Earth's
/// own axis, the inclination of an orbit counts from the Earth's own equator, and an orbit of 90 degrees
/// passes over the poles.
struct UniformRotation {
  double angle_at_epoch_rad;  ///< from the inertial x axis eastward to the Greenwich meridian
  double rate_rad_s;
};

/// The uniform rotation with the Earth's own numbers: the Earth rotation angle at the epoch, with UT1 taken
/// equal to UTC, and the rate that belongs to it (IERS Conventions 2010, chapter 5). Constellations are
/// designed in these axes: the equator and axis of the Earth at the epoch.
///
/// The IAU calls them the celestial intermediate system of the epoch. Here they stay fixed from then on,
/// while the real axis moves on by precession and nutation: by 2 m a day at orbit height on average, and by
/// less than 60 m in the 16 days of the longest simulation of a search.
UniformRotation equator_of_date(const UtcEpoch& epoch);

/// The IAU 2006/2000A model of precession and nutation, for orbits given in axes fixed to the stars (GCRF, in
/// practice the Earth's equator and equinox of the year 2000). The Earth's axis moves in these axes; in
/// 2025 it is 0.14 degrees away from z. UT1 is taken equal to UTC, and polar motion is left out.
struct Iau2006 {
  UtcEpoch epoch;
};

using EarthFrame = std::variant<UniformRotation, Iau2006>;

/// The matrix that turns an inertial position into an Earth-fixed one at the given time after the epoch.
Matrix3 inertial_to_ecef(const UniformRotation& earth, double seconds_since_epoch);
Matrix3 inertial_to_ecef(const Iau2006& earth, double seconds_since_epoch);
Matrix3 inertial_to_ecef(const EarthFrame& earth, double seconds_since_epoch);

}  // namespace walkersim

#pragma once

#include "physics/vectors.hpp"
#include "propagation/utc_epoch.hpp"

/// How the Earth is turned relative to the stars: from inertial to Earth-fixed (ECEF) coordinates.
///
/// To add a model: name it in EarthFrameModel, write its function (in a file of its own if it is long), and
/// add it to the switch in `inertial_to_ecef`.
namespace walkersim {

enum class EarthFrameModel {
  /// The Earth turns at a constant rate about the inertial z axis. No precession, nutation or polar motion.
  /// The inertial axes therefore follow the Earth's axis: z points along it today. This is what MATLAB's
  /// fast_walker_ecef.m does.
  sidereal_rotation,
  /// The IAU 2006/2000A model of precession and nutation. The inertial axes are fixed to the stars (GCRF, in
  /// practice the Earth's equator and equinox of the year 2000). Precession and nutation move the Earth's
  /// axis relative to them, by about 0.14 degrees until 2025, and the Earth turns about the moved axis by the
  /// Earth rotation angle. UT1 is taken equal to UTC, and polar motion is left out. This is what MATLAB's
  /// Satellite Communications Toolbox does.
  iau_2006,
};

struct EarthFrame {
  EarthFrameModel model;
  UtcEpoch epoch;  ///< the date from which seconds are counted
};

/// The matrix that turns an inertial position into an Earth-fixed one at the given time.
Matrix3 inertial_to_ecef(const EarthFrame& frame, double seconds_since_epoch);

}  // namespace walkersim

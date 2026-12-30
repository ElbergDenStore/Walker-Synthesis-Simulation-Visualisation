#pragma once

#include "physics/vectors.hpp"

/// The axes of a satellite, and in which direction it sees a place on the ground.
///
/// A satellite's antenna, and so its pattern of beams, is fixed to the satellite. The satellite is taken to
/// keep the attitude of an orbit frame, as most Earth-pointing satellites do:
/// - down: towards the Earth's centre. The vertical of the ellipsoid would differ by up to 0.19 degrees, less
///   than a tenth of a typical beam; the centre is what the closed formulas for the beam grid use.
/// - along: the direction of flight, made perpendicular to `down`.
/// - across: completes the right-handed set along, across, down. For a northbound satellite it points east.
///
/// The direction of flight is that of the inertial velocity, not of the track on the turning Earth: the
/// attitude follows the orbit. A satellite with yaw steering would turn its beams about `down` by up to about
/// 4 degrees from this; how many beams there are and how strong they are would not change.
namespace walkersim {

/// Position and unit vectors in Earth-fixed coordinates.
struct SatelliteFrame {
  Vector3 position_m;
  Vector3 along;
  Vector3 across;
  Vector3 down;
};

/// The frame of a satellite with this Earth-fixed position and velocity. The velocity is the one seen from
/// the turning Earth, the time derivative of the position; the Earth's rotation is added here.
SatelliteFrame satellite_frame(const Vector3& position_m, const Vector3& velocity_m_s);

/// A direction seen from a satellite as direction cosines, the coordinates in which an array's pattern keeps
/// its shape: u along the flight, v across it. Straight down is (0, 0), and the distance from there is the
/// sine of the nadir angle.
struct Direction {
  double u;
  double v;
};

Direction direction_to(const SatelliteFrame& satellite, const Vector3& place_m);

}  // namespace walkersim

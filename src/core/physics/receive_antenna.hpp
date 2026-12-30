#pragma once

#include "physics/vectors.hpp"
#include "physics/visibility.hpp"

/// How much of an interfering satellite a user's antenna picks up while it points at the serving satellite.
///
/// Interference from the serving satellite itself comes from the same direction as the wanted signal and is
/// received with the same gain. Other satellites stand elsewhere in the sky, and an antenna with gain
/// suppresses them: that is what its gain means.
namespace walkersim {

struct ReceiveAntenna {
  double gain_dBi;  ///< along the antenna's normal
  /// True: a flat array that lies on the ground, faces the zenith and steers its beam electronically; it has
  /// the pattern of array_pattern.hpp. False: a dish that turns towards the satellite.
  bool faces_zenith;
};

/// Gain towards `other`, divided by the gain towards `pointed_at`. Both are unit vectors from the user to a
/// satellite above its horizon.
double relative_receive_gain(const ReceiveAntenna& antenna, const GroundUser& user, const Vector3& pointed_at,
                             const Vector3& other);

}  // namespace walkersim

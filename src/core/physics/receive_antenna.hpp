#pragma once

#include "physics/vectors.hpp"
#include "physics/visibility.hpp"

/// How much of an interfering satellite a user's antenna picks up while it points at the serving satellite.
///
/// Interference from the serving satellite itself comes from the same direction as the wanted signal and is
/// received with the same gain. Other satellites stand elsewhere in the sky, and an antenna with gain
/// suppresses them: that is what its gain means.
namespace walkersim {

enum class RxAntenna {
  flat_array,  ///< lies on the ground, faces the zenith, steers its beam electronically (array_pattern.hpp)
  dish,        ///< turns towards the satellite
};

struct ReceiveAntenna {
  RxAntenna kind;
  double gain_dBi;  ///< along the antenna's normal
};

/// Gain towards `other`, divided by the gain towards `pointed_at`. Both are unit vectors from the user to a
/// satellite above its horizon.
double relative_receive_gain(const ReceiveAntenna& antenna, const GroundUser& user, const Vector3& pointed_at,
                             const Vector3& other);

}  // namespace walkersim

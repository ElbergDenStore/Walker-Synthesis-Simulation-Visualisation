#pragma once

#include <span>

#include "propagation/propagator.hpp"

namespace walkersim {

/// Fills `velocities_m_s` with the Earth-fixed velocity of every satellite at every time: how fast its
/// Earth-fixed position changes. Same layout as `Propagator::positions_ecef`.
///
/// It is the difference of the positions half a second before and after, divided by one second. For an orbit
/// that is right to 1 part in ten million, which turns a direction by less than 1e-7 rad. So a propagator
/// needs to give positions only.
void velocities_ecef(const Propagator& propagator, std::span<const double> seconds_since_epoch,
                     std::span<double> velocities_m_s);

}  // namespace walkersim

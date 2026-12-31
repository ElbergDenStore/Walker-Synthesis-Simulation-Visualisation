#include "propagation/teme.hpp"

#include <erfa.h>

namespace walkersim {

Matrix3 teme_to_ecef(const UtcEpoch& epoch, double seconds_since_epoch) {
  constexpr double SECONDS_PER_DAY = 86400;
  return turn_axes_about_z(
      eraGmst82(epoch.julian_day, epoch.day_fraction + seconds_since_epoch / SECONDS_PER_DAY));
}

}  // namespace walkersim

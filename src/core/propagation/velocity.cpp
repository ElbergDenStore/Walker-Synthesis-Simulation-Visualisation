#include "propagation/velocity.hpp"

#include <cstddef>
#include <vector>

namespace walkersim {

void velocities_ecef(const Propagator& propagator, std::span<const double> seconds_since_epoch,
                     std::span<double> velocities_m_s) {
  constexpr double HALF_A_SECOND = 0.5;
  std::vector<double> before(seconds_since_epoch.begin(), seconds_since_epoch.end());
  std::vector<double> after = before;
  for (double& seconds : before) seconds -= HALF_A_SECOND;
  for (double& seconds : after) seconds += HALF_A_SECOND;

  std::vector<double> positions_before_m(velocities_m_s.size());
  std::vector<double> positions_after_m(velocities_m_s.size());
  propagator.positions_ecef(before, positions_before_m);
  propagator.positions_ecef(after, positions_after_m);
  // The two times are one second apart, so the metres moved are the metres per second.
  for (std::size_t i = 0; i < velocities_m_s.size(); ++i) {
    velocities_m_s[i] = positions_after_m[i] - positions_before_m[i];
  }
}

}  // namespace walkersim

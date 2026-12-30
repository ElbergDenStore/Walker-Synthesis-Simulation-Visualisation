#include "propagation/position_array.hpp"

#include <stdexcept>

namespace walkersim {

void check_position_array(std::span<const double> positions, std::size_t num_times,
                          std::size_t num_satellites) {
  if (positions.size() != num_times * num_satellites * 3) {
    throw std::invalid_argument("positions_m must have room for [time, satellite, xyz]");
  }
}

void rotate_positions(std::span<double> positions, std::size_t num_satellites, std::size_t time_step,
                      const Matrix3& rotation) {
  const std::span<double> at_this_time =
      positions.subspan(time_step * num_satellites * 3, num_satellites * 3);
  for (std::size_t sat = 0; sat < num_satellites; ++sat) {
    const std::span<double> xyz = at_this_time.subspan(sat * 3, 3);
    const Vector3 rotated = multiply(rotation, Vector3{xyz[0], xyz[1], xyz[2]});
    for (std::size_t axis = 0; axis < 3; ++axis) xyz[axis] = rotated[axis];
  }
}

}  // namespace walkersim

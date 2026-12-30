#pragma once

#include <cstddef>
#include <span>

#include "physics/vectors.hpp"

/// What every propagator does with its output, an array of positions in the order [time, satellite, xyz].
namespace walkersim {

/// Throws std::invalid_argument unless the array holds exactly that many positions.
void check_position_array(std::span<const double> positions, std::size_t num_times,
                          std::size_t num_satellites);

/// Replaces the position of each satellite at one time step by `rotation` times that position.
void rotate_positions(std::span<double> positions, std::size_t num_satellites, std::size_t time_step,
                      const Matrix3& rotation);

}  // namespace walkersim

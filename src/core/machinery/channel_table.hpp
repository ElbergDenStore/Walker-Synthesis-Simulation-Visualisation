#pragma once

#include <cstdint>
#include <vector>

#include "physics/beam_gain.hpp"

namespace walkersim {

/// The beams of one satellite that share a channel, arranged so that the sum of what they radiate takes far
/// fewer steps than beams times the formula in physics/beam_gain.hpp.
///
/// Two things make it fast:
/// - The array factor of a rectangular array is a factor in u times a factor in v. Beam centres lie on a
///   grid, where a few lines of constant u cross a few lines of constant v. So the factors are computed once
///   for each line, not for each beam.
/// - The factor needs sines of the difference between the direction and the line. They follow from the sines
///   and cosines of both, and those of the lines are computed once and for all (`Line`).
class ChannelTable {
 public:
  ChannelTable(const SatelliteBeams& beams, std::int32_t channel);

  /// The sum of `EIRP_density_mW_Hz` over all beams on the channel.
  double EIRP_density_mW_Hz(const Direction& direction) const;

 private:
  /// A coordinate, u or v, that some beam centres share. With x = pi/2 times the position and N elements,
  /// the array factor is sin(N x) / (N sin(x)) for differences of x.
  struct Line {
    double position;
    double sin_x, cos_x;
    double sin_Nx, cos_Nx;
  };

  /// The lines of beam centres along one axis of the array.
  struct Axis {
    int num_elements;
    std::vector<Line> lines;
  };

  static Line line_at(int num_elements, double position);
  static Axis axis_with_lines_at(int num_elements, const std::vector<double>& positions);
  /// The square of the array factor in a direction, for beams centred on each of the lines, [line].
  static std::vector<double> array_power_gains(const Axis& axis, double position);

  bool elements_face_beam_;
  double steering_loss_cos_exponent_;
  Axis u_;
  Axis v_;
  std::vector<double> unsteered_EIRP_mW_Hz_;  ///< [v line, u line]; 0 where lines cross without a beam
};

}  // namespace walkersim

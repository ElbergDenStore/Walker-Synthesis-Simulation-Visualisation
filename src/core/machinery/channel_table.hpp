#pragma once

#include <cstddef>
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
///
/// So the formula of one beam stands here a second time, in another order: `array_factor` of
/// physics/array_pattern.hpp in `array_power_gains`, and the rest of `EIRP_density_mW_Hz` of
/// physics/beam_gain.cpp in the function of the same name. Change them together.
class ChannelTable {
 public:
  ChannelTable(const SatelliteBeams& beams, std::int32_t channel);

  std::size_t num_beams() const { return num_beams_; }

  /// The sum of `EIRP_density_mW_Hz` over all beams on the channel.
  double EIRP_density_mW_Hz(const Direction& direction) const;

 private:
  /// A value of u or of v that some beam centres share, with what the array factor needs of it. For N
  /// elements that factor is sin(N x) / (N sin(x)), where x is pi/2 times a difference of direction cosines.
  struct Line {
    double direction_cosine;
    double sin_x, cos_x;    ///< of x = pi/2 times the direction cosine
    double sin_Nx, cos_Nx;  ///< of N x
  };

  /// The lines of beam centres along one axis of the array.
  struct Axis {
    int num_elements;
    std::vector<Line> lines;
  };

  static Line line_at(int num_elements, double direction_cosine);
  static Axis axis_with_lines_at(int num_elements, const std::vector<double>& direction_cosines);
  /// The square of the array factor in a direction, for beams centred on each of the lines, [line].
  static std::vector<double> array_power_gains(const Axis& axis, double direction_cosine);

  bool elements_face_beam_;
  double steering_loss_cos_exponent_;
  Axis u_;
  Axis v_;
  /// [v line, u line], what the beam where the two lines cross would radiate at its centre without steering
  /// loss; 0 where they cross without a beam.
  std::vector<double> unsteered_EIRP_mW_Hz_;
  std::size_t num_beams_;
};

}  // namespace walkersim

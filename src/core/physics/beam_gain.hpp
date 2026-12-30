#pragma once

#include <cstdint>
#include <vector>

#include "physics/satellite_frame.hpp"

/// What the spot beams of one satellite radiate in a given direction.
///
/// The beams are formed by one flat rectangular array, so each has the pattern of array_pattern.hpp around
/// its own centre. All satellites are alike and carry the same beams, each in its own frame.
///
/// All powers are EIRP densities, before any loss on the way. src/walkersim/reference/beam_gain.py writes the
/// model out.
namespace walkersim {

/// Marks a user without a serving beam.
constexpr std::int32_t NO_BEAM = -1;

/// The beams of one satellite and the array that forms them.
struct SatelliteBeams {
  std::vector<double> u_center;             ///< [beam]
  std::vector<double> v_center;             ///< [beam]
  std::vector<double> EIRP_density_dBm_Hz;  ///< [beam], at the beam's centre
  std::vector<std::int32_t> channel;        ///< [beam], which part of the band it uses, from 0
  int num_elements_u;
  int num_elements_v;
  bool elements_face_beam;            ///< elements are tilted to the beam's centre; otherwise straight down
  double steering_loss_cos_exponent;  ///< the gain of an element is cos(angle from its normal)^this
};

/// The beams, prepared for looking up many directions.
class BeamPattern {
 public:
  explicit BeamPattern(const SatelliteBeams& beams);

  /// The beam whose centre is nearest in (u, v), however far away it is; of equally near ones, the first.
  std::int32_t nearest_beam(const Direction& direction) const;

  /// What one beam radiates in this direction.
  double EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const;

  /// The sum of all beams on the channel of `beam`, that beam included.
  double co_channel_EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const;

 private:
  struct Center {
    double u;
    double v;
    std::int32_t beam;
  };

  /// The coordinate u or v that some beam centres share, and what its array factor needs (see beam_gain.cpp).
  struct CenterLine {
    double position;
    double sin_x, cos_x;
    double sin_Nx, cos_Nx;
  };

  /// The beams of one channel as a table: a beam centre lies where a line of constant u crosses one of
  /// constant v. A regular grid has far fewer lines than beams.
  struct Channel {
    std::vector<CenterLine> u_lines;
    std::vector<CenterLine> v_lines;
    std::vector<double> EIRP_mW_Hz;  ///< [v line, u line], from `full_EIRP_mW_Hz_`; 0 where no beam is
  };

  static CenterLine center_line(int num_elements, double position);
  static std::vector<double> array_power_gains(int num_elements, const std::vector<CenterLine>& lines,
                                               double position);
  Channel channel_table(std::int32_t channel) const;

  SatelliteBeams beams_;
  std::vector<Center> centers_by_v_;
  std::vector<Channel> channels_;
  /// EIRP density that each beam would have at its centre if its elements faced the centre, [beam]. The given
  /// EIRP is what the loss of elements that face straight down leaves at the centre.
  std::vector<double> full_EIRP_mW_Hz_;
};

}  // namespace walkersim

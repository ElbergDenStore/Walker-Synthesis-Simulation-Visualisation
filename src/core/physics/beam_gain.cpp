#include "physics/beam_gain.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#include <numbers>

#include "physics/array_pattern.hpp"
#include "physics/decibels.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

double squared(double value) { return value * value; }

/// The different values, in rising order.
std::vector<double> without_repeats(std::vector<double> values) {
  std::ranges::sort(values);
  values.erase(std::unique(values.begin(), values.end()), values.end());
  return values;
}

std::size_t index_in(const std::vector<double>& sorted_values, double value) {
  return std::ranges::lower_bound(sorted_values, value) - sorted_values.begin();
}

}  // namespace

BeamPattern::BeamPattern(const SatelliteBeams& beams) : beams_(beams) {
  const std::size_t num_beams = beams.u_center.size();
  for (std::size_t beam = 0; beam < num_beams; ++beam) {
    const double u = beams.u_center[beam];
    const double v = beams.v_center[beam];
    const double loss_at_center =
        beams.elements_face_beam ? 1 : element_gain(u, v, beams.steering_loss_cos_exponent);
    centers_by_v_.push_back({u, v, static_cast<std::int32_t>(beam)});
    full_EIRP_mW_Hz_.push_back(from_dB(beams.EIRP_density_dBm_Hz[beam]) / loss_at_center);
  }
  std::ranges::sort(centers_by_v_, {}, &Center::v);

  for (std::int32_t channel = 0; channel <= std::ranges::max(beams.channel); ++channel) {
    channels_.push_back(channel_table(channel));
  }
}

BeamPattern::Channel BeamPattern::channel_table(std::int32_t channel) const {
  std::vector<double> u_of_beams, v_of_beams, EIRP_of_beams;
  for (std::size_t beam = 0; beam < beams_.channel.size(); ++beam) {
    if (beams_.channel[beam] != channel) continue;
    u_of_beams.push_back(beams_.u_center[beam]);
    v_of_beams.push_back(beams_.v_center[beam]);
    EIRP_of_beams.push_back(full_EIRP_mW_Hz_[beam]);
  }
  const std::vector<double> u_values = without_repeats(u_of_beams);
  const std::vector<double> v_values = without_repeats(v_of_beams);

  Channel table;
  for (const double u : u_values) table.u_lines.push_back(center_line(beams_.num_elements_u, u));
  for (const double v : v_values) table.v_lines.push_back(center_line(beams_.num_elements_v, v));
  table.EIRP_mW_Hz.resize(u_values.size() * v_values.size(), 0);
  for (std::size_t i = 0; i < EIRP_of_beams.size(); ++i) {
    const std::size_t row = index_in(v_values, v_of_beams[i]);
    table.EIRP_mW_Hz[row * u_values.size() + index_in(u_values, u_of_beams[i])] += EIRP_of_beams[i];
  }
  return table;
}

BeamPattern::CenterLine BeamPattern::center_line(int num_elements, double position) {
  const double x = pi / 2 * position;
  return {position, std::sin(x), std::cos(x), std::sin(num_elements * x), std::cos(num_elements * x)};
}

/// The square of `array_factor` for beams centred on each of the lines.
///
/// sin(a - b) = sin(a) cos(b) - cos(a) sin(b) spares two sines for every line. Close to a centre, where the
/// factor is nearly 0 / 0, this would lose digits, and `array_factor` itself is used.
std::vector<double> BeamPattern::array_power_gains(int num_elements, const std::vector<CenterLine>& lines,
                                                   double position) {
  constexpr double CLOSE = 1e-3;
  const CenterLine here = center_line(num_elements, position);
  std::vector<double> gains(lines.size());
  for (std::size_t i = 0; i < lines.size(); ++i) {
    const CenterLine& line = lines[i];
    if (std::abs(position - line.position) < CLOSE) {
      gains[i] = squared(array_factor(num_elements, position - line.position));
      continue;
    }
    const double sin_x = here.sin_x * line.cos_x - here.cos_x * line.sin_x;
    const double sin_Nx = here.sin_Nx * line.cos_Nx - here.cos_Nx * line.sin_Nx;
    gains[i] = squared(sin_Nx / (num_elements * sin_x));
  }
  return gains;
}

/// A satellite can have more than a thousand beams, so not all are compared. In the list sorted by v, the
/// search starts at the direction's own v and moves away from it on both sides, until the difference in v
/// alone is larger than the smallest distance found.
std::int32_t BeamPattern::nearest_beam(const Direction& direction) const {
  std::int32_t nearest = NO_BEAM;
  double smallest_distance_squared = std::numeric_limits<double>::infinity();
  // Looks at one beam, and returns whether beams further away in v can still be nearer.
  const auto compare = [&](const Center& center) {
    const double dv_squared = squared(direction.v - center.v);
    if (dv_squared > smallest_distance_squared) return false;
    const double distance_squared = squared(direction.u - center.u) + dv_squared;
    const bool is_tie = distance_squared == smallest_distance_squared;
    if (distance_squared < smallest_distance_squared || (is_tie && center.beam < nearest)) {
      nearest = center.beam;
      smallest_distance_squared = distance_squared;
    }
    return true;
  };

  const auto first_above = std::ranges::lower_bound(centers_by_v_, direction.v, {}, &Center::v);
  std::size_t above = first_above - centers_by_v_.begin();
  std::size_t below = above;
  while (above < centers_by_v_.size() && compare(centers_by_v_[above])) ++above;
  while (below > 0 && compare(centers_by_v_[below - 1])) --below;
  return nearest;
}

double BeamPattern::EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const {
  const double du = direction.u - beams_.u_center[beam];
  const double dv = direction.v - beams_.v_center[beam];
  const double field = array_factor(beams_.num_elements_u, du) * array_factor(beams_.num_elements_v, dv);
  const double exponent = beams_.steering_loss_cos_exponent;
  const double element = beams_.elements_face_beam ? element_gain(du, dv, exponent)
                                                   : element_gain(direction.u, direction.v, exponent);
  return full_EIRP_mW_Hz_[beam] * squared(field) * element;
}

/// No beam is left out for being far away. The sum is affordable because the array factor of a rectangular
/// array is a product of one factor in u and one in v: the factors are computed once for each line of beam
/// centres, not for each beam.
double BeamPattern::co_channel_EIRP_density_mW_Hz(std::int32_t beam, const Direction& direction) const {
  const Channel& channel = channels_[beams_.channel[beam]];
  const std::vector<double> gain_u = array_power_gains(beams_.num_elements_u, channel.u_lines, direction.u);
  const std::vector<double> gain_v = array_power_gains(beams_.num_elements_v, channel.v_lines, direction.v);
  const double exponent = beams_.steering_loss_cos_exponent;

  // First add up the beams along each line of constant u, then these sums.
  std::vector<double> sum_along_v(gain_u.size(), 0);
  for (std::size_t row = 0; row < gain_v.size(); ++row) {
    const double* EIRP_in_row = &channel.EIRP_mW_Hz[row * gain_u.size()];
    for (std::size_t column = 0; column < gain_u.size(); ++column) {
      double EIRP = EIRP_in_row[column] * gain_v[row];
      if (beams_.elements_face_beam) {
        EIRP *= element_gain(direction.u - channel.u_lines[column].position,
                             direction.v - channel.v_lines[row].position, exponent);
      }
      sum_along_v[column] += EIRP;
    }
  }
  double sum = 0;
  for (std::size_t column = 0; column < gain_u.size(); ++column) sum += sum_along_v[column] * gain_u[column];
  // Elements that face straight down have the same gain towards this direction whichever beam they form.
  return beams_.elements_face_beam ? sum : sum * element_gain(direction.u, direction.v, exponent);
}

}  // namespace walkersim

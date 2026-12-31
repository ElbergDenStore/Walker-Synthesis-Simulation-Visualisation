#include "machinery/channel_table.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <numbers>

#include "physics/array_pattern.hpp"

namespace walkersim {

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

ChannelTable::ChannelTable(const SatelliteBeams& beams, std::int32_t channel)
    : elements_face_beam_(beams.elements_face_beam),
      steering_loss_cos_exponent_(beams.steering_loss_cos_exponent) {
  std::vector<std::int32_t> beams_on_channel;
  std::vector<double> u_of_beams, v_of_beams;
  for (std::size_t beam = 0; beam < beams.channel.size(); ++beam) {
    if (beams.channel[beam] != channel) continue;
    beams_on_channel.push_back(static_cast<std::int32_t>(beam));
    u_of_beams.push_back(beams.u_center[beam]);
    v_of_beams.push_back(beams.v_center[beam]);
  }
  const std::vector<double> u_values = without_repeats(u_of_beams);
  const std::vector<double> v_values = without_repeats(v_of_beams);
  u_ = axis_with_lines_at(beams.num_elements_u, u_values);
  v_ = axis_with_lines_at(beams.num_elements_v, v_values);

  unsteered_EIRP_mW_Hz_.resize(v_values.size() * u_values.size(), 0);
  for (const std::int32_t beam : beams_on_channel) {
    const std::size_t row = index_in(v_values, beams.v_center[beam]);
    const std::size_t column = index_in(u_values, beams.u_center[beam]);
    // Several beams can have the same centre.
    unsteered_EIRP_mW_Hz_[row * u_values.size() + column] += unsteered_EIRP_density_mW_Hz(beams, beam);
  }
}

ChannelTable::Line ChannelTable::line_at(int num_elements, double position) {
  const double x = std::numbers::pi / 2 * position;
  return {position, std::sin(x), std::cos(x), std::sin(num_elements * x), std::cos(num_elements * x)};
}

ChannelTable::Axis ChannelTable::axis_with_lines_at(int num_elements, const std::vector<double>& positions) {
  Axis axis{num_elements, {}};
  for (const double position : positions) axis.lines.push_back(line_at(num_elements, position));
  return axis;
}

/// sin(a - b) = sin(a) cos(b) - cos(a) sin(b) spares two sines for every line. Close to a line, where the
/// factor is nearly 0 / 0, this would lose digits, and `array_factor` itself is used.
std::vector<double> ChannelTable::array_power_gains(const Axis& axis, double position) {
  constexpr double CLOSE = 1e-3;
  const Line here = line_at(axis.num_elements, position);
  std::vector<double> gains(axis.lines.size());
  for (std::size_t i = 0; i < axis.lines.size(); ++i) {
    const Line& line = axis.lines[i];
    if (std::abs(position - line.position) < CLOSE) {
      gains[i] = squared(array_factor(axis.num_elements, position - line.position));
      continue;
    }
    const double sin_x = here.sin_x * line.cos_x - here.cos_x * line.sin_x;
    const double sin_Nx = here.sin_Nx * line.cos_Nx - here.cos_Nx * line.sin_Nx;
    gains[i] = squared(sin_Nx / (axis.num_elements * sin_x));
  }
  return gains;
}

double ChannelTable::EIRP_density_mW_Hz(const Direction& direction) const {
  const std::vector<double> gain_u = array_power_gains(u_, direction.u);
  const std::vector<double> gain_v = array_power_gains(v_, direction.v);
  const double exponent = steering_loss_cos_exponent_;

  // First add up the beams along each line of constant u, then these sums.
  std::vector<double> sum_along_v(gain_u.size(), 0);
  for (std::size_t row = 0; row < gain_v.size(); ++row) {
    const double* EIRP_in_row = &unsteered_EIRP_mW_Hz_[row * gain_u.size()];
    for (std::size_t column = 0; column < gain_u.size(); ++column) {
      double EIRP = EIRP_in_row[column] * gain_v[row];
      if (elements_face_beam_) {
        EIRP *= element_gain(direction.u - u_.lines[column].position, direction.v - v_.lines[row].position,
                             exponent);
      }
      sum_along_v[column] += EIRP;
    }
  }
  double sum = 0;
  for (std::size_t column = 0; column < gain_u.size(); ++column) sum += sum_along_v[column] * gain_u[column];
  // Elements that face straight down have the same gain towards this direction whichever beam they form.
  return elements_face_beam_ ? sum : sum * element_gain(direction.u, direction.v, exponent);
}

}  // namespace walkersim

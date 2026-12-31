#include "machinery/channel_table.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <numbers>

#include "physics/array_pattern.hpp"

// The constructor finds the lines of constant u and v on which the beam centres of the channel lie, and
// writes the power of each beam into a table with a column for every u line and a row for every v line. To
// answer for a direction, `array_power_gains` computes one gain for each line, and `EIRP_density_mW_Hz` adds
// up power * (gain of the column) * (gain of the row) * (gain of an element) over the table.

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
  num_beams_ = beams_on_channel.size();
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

ChannelTable::Line ChannelTable::line_at(int num_elements, double direction_cosine) {
  const double x = std::numbers::pi / 2 * direction_cosine;
  return {
      .direction_cosine = direction_cosine,
      .sin_x = std::sin(x),
      .cos_x = std::cos(x),
      .sin_Nx = std::sin(num_elements * x),
      .cos_Nx = std::cos(num_elements * x),
  };
}

ChannelTable::Axis ChannelTable::axis_with_lines_at(int num_elements,
                                                    const std::vector<double>& direction_cosines) {
  Axis axis{num_elements, {}};
  for (const double value : direction_cosines) axis.lines.push_back(line_at(num_elements, value));
  return axis;
}

/// The square of `array_factor`. sin(a - b) = sin(a) cos(b) - cos(a) sin(b) spares two sines for every line.
/// Close to a line, where the factor is nearly 0 / 0, this would lose digits, and `array_factor` itself is
/// used.
std::vector<double> ChannelTable::array_power_gains(const Axis& axis, double direction_cosine) {
  constexpr double CLOSE = 1e-3;
  const Line here = line_at(axis.num_elements, direction_cosine);
  std::vector<double> gains(axis.lines.size());
  for (std::size_t i = 0; i < axis.lines.size(); ++i) {
    const Line& line = axis.lines[i];
    const double offset = direction_cosine - line.direction_cosine;
    if (std::abs(offset) < CLOSE) {
      gains[i] = squared(array_factor(axis.num_elements, offset));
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
  std::vector<double> sum_along_v_mW_Hz(gain_u.size(), 0);
  for (std::size_t row = 0; row < gain_v.size(); ++row) {
    const double* EIRP_in_row_mW_Hz = &unsteered_EIRP_mW_Hz_[row * gain_u.size()];
    for (std::size_t column = 0; column < gain_u.size(); ++column) {
      double EIRP_mW_Hz = EIRP_in_row_mW_Hz[column] * gain_v[row];
      if (elements_face_beam_) {
        EIRP_mW_Hz *= element_gain(direction.u - u_.lines[column].direction_cosine,
                                   direction.v - v_.lines[row].direction_cosine, exponent);
      }
      sum_along_v_mW_Hz[column] += EIRP_mW_Hz;
    }
  }
  double sum_mW_Hz = 0;
  for (std::size_t column = 0; column < gain_u.size(); ++column)
    sum_mW_Hz += sum_along_v_mW_Hz[column] * gain_u[column];
  // Elements that face straight down have the same gain towards this direction whichever beam they form.
  return elements_face_beam_ ? sum_mW_Hz : sum_mW_Hz * element_gain(direction.u, direction.v, exponent);
}

}  // namespace walkersim

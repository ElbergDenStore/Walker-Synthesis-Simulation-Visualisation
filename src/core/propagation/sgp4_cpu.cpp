#include "propagation/sgp4_cpu.hpp"

#include <stdexcept>
#include <string>

#include "propagation/position_array.hpp"
#include "propagation/teme.hpp"

namespace walkersim {

namespace {

constexpr double SECONDS_PER_MINUTE = 60;
constexpr double MINUTES_PER_DAY = 1440;
constexpr double METRES_PER_KILOMETRE = 1000;

/// Vallado's code reports trouble as a number: 1 to 4 for elements that are not an orbit (any more), 6 for a
/// satellite below the ground.
void throw_on_error(const elsetrec& record, std::size_t satellite) {
  if (record.error == 0) return;
  throw std::runtime_error(
      "SGP4 cannot propagate satellite " + std::to_string(satellite) + ": error " +
      std::to_string(record.error) +
      (record.error == 6 ? " (it has decayed)" : " (its elements are not a valid orbit)"));
}

}  // namespace

Sgp4Cpu::Sgp4Cpu(const std::vector<Sgp4MeanElements>& elements, const UtcEpoch& epoch) : epoch_(epoch) {
  for (const Sgp4MeanElements& satellite : elements) {
    satellites_.push_back({start_from_mean_elements(satellite, epoch), 0});
    throw_on_error(satellites_.back().record, satellites_.size() - 1);
  }
}

Sgp4Cpu::Sgp4Cpu(const std::vector<TwoLineElement>& elements, const UtcEpoch& epoch) : epoch_(epoch) {
  for (const TwoLineElement& satellite : elements) {
    const elsetrec record = read_two_line_element(satellite);
    const double days_since_elements =
        (epoch.julian_day - record.jdsatepoch) + (epoch.day_fraction - record.jdsatepochF);
    satellites_.push_back({record, days_since_elements * MINUTES_PER_DAY});
    throw_on_error(record, satellites_.size() - 1);
  }
}

std::size_t Sgp4Cpu::num_sats() const { return satellites_.size(); }

void Sgp4Cpu::positions_teme(std::span<const double> seconds_since_epoch,
                             std::span<double> positions_m) const {
  check_position_array(positions_m, seconds_since_epoch.size(), num_sats());
  for (std::size_t sat = 0; sat < num_sats(); ++sat) {
    // Vallado's code writes into the record at every time step. Each call works on its own copy, so that
    // several threads can propagate at once. The copy is about 1 kB, less work than one time step.
    elsetrec record = satellites_[sat].record;
    for (std::size_t time = 0; time < seconds_since_epoch.size(); ++time) {
      const double minutes =
          satellites_[sat].minutes_since_elements + seconds_since_epoch[time] / SECONDS_PER_MINUTE;
      double position_km[3];
      double velocity_km_s[3];
      SGP4Funcs::sgp4(record, minutes, position_km, velocity_km_s);
      throw_on_error(record, sat);
      for (std::size_t axis = 0; axis < 3; ++axis) {
        positions_m[(time * num_sats() + sat) * 3 + axis] = position_km[axis] * METRES_PER_KILOMETRE;
      }
    }
  }
}

void Sgp4Cpu::positions_ecef(std::span<const double> seconds_since_epoch,
                             std::span<double> positions_m) const {
  positions_teme(seconds_since_epoch, positions_m);
  for (std::size_t time = 0; time < seconds_since_epoch.size(); ++time) {
    rotate_positions(positions_m, num_sats(), time, teme_to_ecef(epoch_, seconds_since_epoch[time]));
  }
}

}  // namespace walkersim

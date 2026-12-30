#include "physics/beam_gain.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numbers>
#include <vector>

#include "physics/constants.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

constexpr double INF = std::numeric_limits<double>::infinity();
constexpr double NOT_A_NUMBER = std::numeric_limits<double>::quiet_NaN();

/// Lower limit of an element's cosine and, in mW/Hz, of the interference, so that neither has a logarithm of
/// minus infinity. The value is MATLAB's `eps`; as a power it is -156.5 dBm/Hz.
constexpr double SMALLEST = std::numeric_limits<double>::epsilon();

double from_dB(double value_dB) { return std::pow(10, value_dB / 10); }
double to_dB(double value) { return 10 * std::log10(value); }

struct Direction {
  double u;
  double v;
};

/// The direction from the satellite to a user who sees it at this elevation and azimuth.
Direction direction_to_user(double elevation_deg, double azimuth_deg, double orbit_height_m) {
  // Law of sines in the triangle of Earth's centre, satellite and user.
  const double sin_nadir_angle = EARTH_RADIUS_EQUATOR_m / (EARTH_RADIUS_EQUATOR_m + orbit_height_m) *
                                 std::cos(elevation_deg * RADIANS_PER_DEGREE);
  // The user lies opposite to where the user sees the satellite.
  const double azimuth_rad = azimuth_deg * RADIANS_PER_DEGREE;
  return {.u = -sin_nadir_angle * std::cos(azimuth_rad), .v = -sin_nadir_angle * std::sin(azimuth_rad)};
}

/// Finds the beam whose centre is nearest to a direction.
///
/// The beams are sorted by v. The search starts at the direction's own v and moves away from it on both
/// sides, until the difference in v alone is larger than the smallest distance found.
class BeamFinder {
 public:
  explicit BeamFinder(const SatelliteBeams& beams) {
    for (std::size_t beam = 0; beam < beams.u_center.size(); ++beam) {
      centers_.push_back({beams.u_center[beam], beams.v_center[beam], static_cast<std::int32_t>(beam)});
    }
    std::ranges::sort(centers_, {}, &Center::v);
  }

  /// Of equally near beams, the one with the lowest number.
  std::int32_t nearest(const Direction& user) const {
    std::int32_t nearest_beam = NO_BEAM;
    double smallest_distance_squared = INF;
    // Keeps the beam if it is the nearest so far. Returns false when this beam and all beyond it are too far
    // away in v.
    const auto consider = [&](const Center& center) {
      const double du = user.u - center.u;
      const double dv = user.v - center.v;
      if (dv * dv > smallest_distance_squared) return false;
      const double distance_squared = du * du + dv * dv;
      const bool is_nearer = distance_squared < smallest_distance_squared;
      const bool is_tie = distance_squared == smallest_distance_squared;
      if (is_nearer || (is_tie && center.beam < nearest_beam)) {
        smallest_distance_squared = distance_squared;
        nearest_beam = center.beam;
      }
      return true;
    };
    const auto start = std::ranges::lower_bound(centers_, user.v, {}, &Center::v);
    for (auto above = start; above != centers_.end(); ++above) {
      if (!consider(*above)) break;
    }
    for (auto below = start; below != centers_.begin(); --below) {
      if (!consider(*(below - 1))) break;
    }
    return nearest_beam;
  }

 private:
  struct Center {
    double u;
    double v;
    std::int32_t beam;
  };
  std::vector<Center> centers_;
};

/// Field strength of a row of N elements relative to its beam's centre: sin(N x) / (N sin(x)), where x is
/// pi/2 times the offset from the centre in u or v.
double array_factor(int num_elements, double offset) {
  if (offset == 0) return 1;
  const double x = pi / 2 * offset;
  return std::sin(num_elements * x) / (num_elements * std::sin(x));
}

/// Power gain of one element, relative to its normal, towards a direction with this offset from the normal.
double element_gain(double u_offset, double v_offset, double cos_exponent) {
  const double sine_squared = std::min(u_offset * u_offset + v_offset * v_offset, 1.0);
  return std::pow(std::max(std::sqrt(1 - sine_squared), SMALLEST), cos_exponent);
}

/// EIRP density in mW/Hz that each beam would have at its centre if its elements faced the centre.
///
/// The given EIRP already contains the loss of elements that face straight down, so it is taken out here.
/// `power_towards_user` puts in the loss for the direction of the user instead.
std::vector<double> power_without_element_loss(const SatelliteBeams& beams) {
  std::vector<double> power_mW_Hz;
  for (std::size_t beam = 0; beam < beams.u_center.size(); ++beam) {
    const double gain_at_center =
        beams.elements_face_beam
            ? 1
            : element_gain(beams.u_center[beam], beams.v_center[beam], beams.steering_loss_cos_exponent);
    power_mW_Hz.push_back(from_dB(beams.EIRP_density_dBm_Hz[beam]) / gain_at_center);
  }
  return power_mW_Hz;
}

/// EIRP density of one beam towards the user, in mW/Hz.
double power_towards_user(const SatelliteBeams& beams, const std::vector<double>& full_power,
                          std::int32_t beam, const Direction& user) {
  const double du = user.u - beams.u_center[beam];
  const double dv = user.v - beams.v_center[beam];
  const double field = array_factor(beams.num_elements_u, du) * array_factor(beams.num_elements_v, dv);
  const double exponent = beams.steering_loss_cos_exponent;
  const double element =
      beams.elements_face_beam ? element_gain(du, dv, exponent) : element_gain(user.u, user.v, exponent);
  return full_power[beam] * element * field * field;
}

/// Sum over the co-channel neighbours of the serving beam, in mW/Hz, as if all transmit all the time.
double neighbour_power(const SatelliteBeams& beams, const std::vector<double>& full_power,
                       std::int32_t serving_beam, const Direction& user) {
  const std::size_t max_neighbours = beams.neighbours.size() / beams.u_center.size();
  double sum = 0;
  for (const std::int32_t beam : beams.neighbours.subspan(serving_beam * max_neighbours, max_neighbours)) {
    if (beam != NO_BEAM) sum += power_towards_user(beams, full_power, beam, user);
  }
  return sum;
}

}  // namespace

void compute_beam_signals(const SatelliteBeams& beams, double orbit_height_m,
                          const InterferenceSettings& interference, std::span<const double> elevation_deg,
                          std::span<const double> azimuth_deg, const BeamSignals& signals) {
  const BeamFinder beam_finder(beams);
  const std::vector<double> full_power = power_without_element_loss(beams);

  for (std::size_t cell = 0; cell < elevation_deg.size(); ++cell) {
    if (std::isnan(elevation_deg[cell]) || std::isnan(azimuth_deg[cell])) {
      signals.serving_beam[cell] = NO_BEAM;
      signals.carrier_EIRP_density_dBm_Hz[cell] = NOT_A_NUMBER;
      signals.interference_EIRP_density_dBm_Hz[cell] = NOT_A_NUMBER;
      continue;
    }
    const Direction user = direction_to_user(elevation_deg[cell], azimuth_deg[cell], orbit_height_m);
    const std::int32_t serving_beam = beam_finder.nearest(user);
    signals.serving_beam[cell] = serving_beam;
    signals.carrier_EIRP_density_dBm_Hz[cell] =
        to_dB(power_towards_user(beams, full_power, serving_beam, user));

    if (interference.ignored) {
      signals.interference_EIRP_density_dBm_Hz[cell] = -INF;
      continue;
    }
    const double power_mW_Hz =
        interference.resource_utilisation * neighbour_power(beams, full_power, serving_beam, user);
    signals.interference_EIRP_density_dBm_Hz[cell] = to_dB(std::max(power_mW_Hz, SMALLEST));
  }
}

}  // namespace walkersim

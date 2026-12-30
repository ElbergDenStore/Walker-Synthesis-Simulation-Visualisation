#include "propagation/sgp4_cpu.hpp"

#include <erfa.h>

#include <algorithm>
#include <clocale>
#include <cmath>
#include <stdexcept>

#include "physics/constants.hpp"
#include "propagation/earth_frame.hpp"

namespace walkersim {

namespace {

constexpr double SECONDS_PER_MINUTE = 60;
constexpr double MINUTES_PER_DAY = 1440;
constexpr double SECONDS_PER_DAY = 86400;
constexpr double METRES_PER_KILOMETRE = 1000;

/// Vallado's "improved" mode. The other mode, 'a', copies old US Air Force software and differs only for
/// orbits longer than 225 minutes.
constexpr char OPERATION_MODE = 'i';

/// From TEME to Earth-fixed axes: one turn about z by Greenwich mean sidereal time.
///
/// SGP4 has its own rotation because it has its own axes. TEME ("true equator, mean equinox") has z along the
/// Earth's axis of the day and x near the equinox of the day, at the point from which Greenwich mean sidereal
/// time is counted. So precession and nutation are already in SGP4's positions, and the matrices in
/// earth_frame.hpp would be wrong here: `toolbox` starts from axes fixed to the stars, and `gmst` keeps only
/// the linear part of the sidereal time.
///
/// The sidereal time is the full IAU 1982 formula, the one SGP4 is defined with (Vallado et al., AIAA
/// 2006-6753, appendix C). As in the toolbox, UT1 is taken equal to UTC and polar motion, about 10 m, is left
/// out.
Matrix3 teme_to_ecef(const UtcEpoch& epoch, double seconds_since_epoch) {
  const double angle =
      eraGmst82(epoch.julian_day, epoch.day_fraction + seconds_since_epoch / SECONDS_PER_DAY);
  const double cosine = std::cos(angle);
  const double sine = std::sin(angle);
  return {{
      {cosine, sine, 0},
      {-sine, cosine, 0},
      {0, 0, 1},
  }};
}

/// From axes fixed to the stars (GCRF) to TEME, by way of the Earth-fixed axes: the product of the transposed
/// `teme_to_ecef`, which turns the other way, and the `toolbox` matrix.
Matrix3 gcrf_to_teme(const UtcEpoch& epoch) {
  const Matrix3 gcrf_to_ecef = inertial_to_ecef({EarthFrameModel::toolbox, epoch}, 0);
  const Matrix3 from_teme = teme_to_ecef(epoch, 0);
  Matrix3 product{};
  for (int row = 0; row < 3; ++row) {
    for (int column = 0; column < 3; ++column) {
      for (int k = 0; k < 3; ++k) product[row][column] += from_teme[k][row] * gcrf_to_ecef[k][column];
    }
  }
  return product;
}

/// One orbit of `sgp4_mean_elements`: turned by `rotation`, then written as mean elements.
Sgp4MeanElements turned_mean_elements(const CircularOrbit& orbit, const Matrix3& rotation) {
  // Two directions describe the orbit and the satellite's place on it. Turn both.
  const double cos_node = std::cos(orbit.ascending_node_rad);
  const double sin_node = std::sin(orbit.ascending_node_rad);
  const double cos_inclination = std::cos(orbit.inclination_rad);
  const double sin_inclination = std::sin(orbit.inclination_rad);
  const double cos_latitude = std::cos(orbit.argument_of_latitude_rad);
  const double sin_latitude = std::sin(orbit.argument_of_latitude_rad);
  const Vector3 to_satellite = {
      cos_node * cos_latitude - sin_node * cos_inclination * sin_latitude,
      sin_node * cos_latitude + cos_node * cos_inclination * sin_latitude,
      sin_inclination * sin_latitude,
  };
  const Vector3 orbit_normal = {sin_node * sin_inclination, -cos_node * sin_inclination, cos_inclination};
  const Vector3 satellite = multiply(rotation, to_satellite);
  const Vector3 normal = multiply(rotation, orbit_normal);

  // Read the angles off the turned directions.
  const double inclination = std::atan2(std::hypot(normal[0], normal[1]), normal[2]);
  const double node = std::atan2(normal[0], -normal[1]);
  const Vector3 to_node = {std::cos(node), std::sin(node), 0};
  const Vector3 to_quarter_orbit = {
      -std::cos(inclination) * std::sin(node),
      std::cos(inclination) * std::cos(node),
      std::sin(inclination),
  };
  const double argument_of_latitude = std::atan2(dot(satellite, to_quarter_orbit), dot(satellite, to_node));

  const double r = orbit.radius_m;
  return {
      // Kepler's third law
      .mean_motion_rad_s = std::sqrt(EARTH_GRAVITATIONAL_PARAMETER_m3_s2 / (r * r * r)),
      .eccentricity = 0,
      .inclination_rad = inclination,
      .ascending_node_rad = node,
      .argument_of_perigee_rad = argument_of_latitude,
      .mean_anomaly_rad = 0,
  };
}

/// Lets Vallado's code read a two-line element, with two precautions it needs from its caller.
elsetrec read_two_line_element(const TwoLineElement& element) {
  constexpr std::size_t LENGTH = 69;
  std::string line1 = element.line1;
  std::string line2 = element.line2;
  if (line1.size() != LENGTH || line2.size() != LENGTH || !line1.starts_with("1 ") ||
      !line2.starts_with("2 ")) {
    throw std::invalid_argument(
        "not a two-line element (two lines of 69 characters, starting with 1 and 2):\n" + line1 + "\n" +
        line2);
  }

  // The last character is a checksum, which the code would read as one more digit of the number before it.
  // A catalogue number with leading spaces would shift the fields after it. The code writes into the lines
  // and expects 130 characters of room.
  for (std::string* line : {&line1, &line2}) {
    line->pop_back();
    std::replace(line->begin() + 2, line->begin() + 7, ' ', '0');
    line->resize(130);
  }

  // The code reads numbers with sscanf, which expects a decimal comma if a plotting window has switched the
  // program to, say, a Danish locale.
  const std::string locale = std::setlocale(LC_NUMERIC, nullptr);
  std::setlocale(LC_NUMERIC, "C");
  elsetrec record{};
  double unused = 0;
  constexpr char NO_TIME_RANGE = 'c';
  SGP4Funcs::twoline2rv(line1.data(), line2.data(), NO_TIME_RANGE, ' ', OPERATION_MODE, wgs72, unused, unused,
                        unused, record);
  std::setlocale(LC_NUMERIC, locale.c_str());
  return record;
}

elsetrec start_from_mean_elements(const Sgp4MeanElements& elements, const UtcEpoch& epoch) {
  constexpr double JULIAN_DATE_1950 = 2433281.5;  // SGP4 counts days from here
  constexpr double NO_DRAG = 0;
  const double days_since_1950 = (epoch.julian_day - JULIAN_DATE_1950) + epoch.day_fraction;
  elsetrec record{};
  SGP4Funcs::sgp4init(wgs72, OPERATION_MODE, "00000", days_since_1950, NO_DRAG, 0, 0, elements.eccentricity,
                      elements.argument_of_perigee_rad, elements.inclination_rad, elements.mean_anomaly_rad,
                      elements.mean_motion_rad_s * SECONDS_PER_MINUTE, elements.ascending_node_rad, record);
  return record;
}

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

std::vector<Sgp4MeanElements> sgp4_mean_elements(const std::vector<CircularOrbit>& orbits,
                                                 const UtcEpoch& epoch) {
  const Matrix3 rotation = gcrf_to_teme(epoch);
  std::vector<Sgp4MeanElements> elements;
  for (const CircularOrbit& orbit : orbits) elements.push_back(turned_mean_elements(orbit, rotation));
  return elements;
}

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

std::size_t Sgp4Cpu::num_satellites() const { return satellites_.size(); }

void Sgp4Cpu::positions_teme(std::span<const double> seconds_since_epoch,
                             std::span<double> positions_m) const {
  if (positions_m.size() != seconds_since_epoch.size() * num_satellites() * 3) {
    throw std::invalid_argument("positions_m must have room for [time, satellite, xyz]");
  }
  for (std::size_t sat = 0; sat < num_satellites(); ++sat) {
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
        positions_m[(time * num_satellites() + sat) * 3 + axis] = position_km[axis] * METRES_PER_KILOMETRE;
      }
    }
  }
}

void Sgp4Cpu::positions_ecef(std::span<const double> seconds_since_epoch,
                             std::span<double> positions_m) const {
  positions_teme(seconds_since_epoch, positions_m);

  // Turn the positions in place, with one rotation for all satellites at the same time.
  auto position = positions_m.begin();
  for (const double seconds : seconds_since_epoch) {
    const Matrix3 rotation = teme_to_ecef(epoch_, seconds);
    for (std::size_t sat = 0; sat < num_satellites(); ++sat) {
      const Vector3 teme = {position[0], position[1], position[2]};
      position = std::ranges::copy(multiply(rotation, teme), position).out;
    }
  }
}

}  // namespace walkersim

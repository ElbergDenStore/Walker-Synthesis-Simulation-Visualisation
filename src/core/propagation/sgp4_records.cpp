#include "propagation/sgp4_records.hpp"

#include <algorithm>
#include <clocale>
#include <stdexcept>

namespace walkersim {

namespace {

/// Vallado's "improved" mode. The other mode, 'a', copies old US Air Force software and differs only for
/// orbits longer than 225 minutes.
constexpr char OPERATION_MODE = 'i';

}  // namespace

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
  constexpr double SECONDS_PER_MINUTE = 60;
  const double days_since_1950 = (epoch.julian_day - JULIAN_DATE_1950) + epoch.day_fraction;
  elsetrec record{};
  SGP4Funcs::sgp4init(wgs72, OPERATION_MODE, "00000", days_since_1950, NO_DRAG, 0, 0, elements.eccentricity,
                      elements.argument_of_perigee_rad, elements.inclination_rad, elements.mean_anomaly_rad,
                      elements.mean_motion_rad_s * SECONDS_PER_MINUTE, elements.ascending_node_rad, record);
  return record;
}

}  // namespace walkersim

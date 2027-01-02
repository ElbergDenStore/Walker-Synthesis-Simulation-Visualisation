#pragma once

namespace walkersim {

/// A date and time in UTC, as a Julian date split in two so that no precision is lost.
/// The date is the sum. How it is split does not matter, as long as `day_fraction` is small.
struct UtcEpoch {
  double julian_day;    ///< whole days, for example 2451545.0 for 2000-01-01 12:00
  double day_fraction;  ///< the rest, in days
};

}  // namespace walkersim

#pragma once

#include <cmath>

/// Decibels of a power ratio, or of a power relative to a unit such as mW/Hz.
namespace walkersim {

inline double from_dB(double value_dB) { return std::pow(10, value_dB / 10); }

inline double to_dB(double value) { return 10 * std::log10(value); }

}  // namespace walkersim

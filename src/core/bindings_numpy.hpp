#pragma once

#include <pybind11/numpy.h>

#include <cstddef>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <string>
#include <vector>

#include "physics/visibility.hpp"

/// How the bindings read NumPy arrays: any array of numbers is accepted, and is converted to the type and the
/// memory order that the kernels need.
namespace walkersim {

using DoubleArray = pybind11::array_t<double, pybind11::array::c_style | pybind11::array::forcecast>;
using IndexArray = pybind11::array_t<std::int32_t, pybind11::array::c_style | pybind11::array::forcecast>;

inline std::span<const double> as_span(const DoubleArray& array) {
  return {array.data(), static_cast<std::size_t>(array.size())};
}

inline std::span<const std::int32_t> as_span(const IndexArray& array) {
  return {array.data(), static_cast<std::size_t>(array.size())};
}

/// Refuses an array called `name` in which a number is not from `smallest` to `count` - 1. The kernels use
/// such numbers as places in their arrays and do not check them.
inline void check_indices(const char* name, const IndexArray& indices, std::int32_t smallest,
                          std::size_t count) {
  const std::int64_t largest = static_cast<std::int64_t>(count) - 1;
  for (const std::int32_t index : as_span(indices)) {
    if (index >= smallest && index <= largest) continue;
    throw std::invalid_argument(std::string(name) + " holds " + std::to_string(index) +
                                ", but its numbers must be from " + std::to_string(smallest) + " to " +
                                std::to_string(largest));
  }
}

/// Satellites [satellite, xyz] at one moment, copied into the one array per coordinate that kernels take.
struct SatelliteCoordinates {
  std::vector<double> x_m, y_m, z_m;

  explicit SatelliteCoordinates(const DoubleArray& satellites_m) {
    if (satellites_m.ndim() != 2 || satellites_m.shape(1) != 3) {
      throw std::invalid_argument("satellites_m must be [satellite, xyz]");
    }
    const auto xyz = satellites_m.unchecked<2>();
    for (pybind11::ssize_t sat = 0; sat < xyz.shape(0); ++sat) {
      x_m.push_back(xyz(sat, 0));
      y_m.push_back(xyz(sat, 1));
      z_m.push_back(xyz(sat, 2));
    }
  }

  SatellitePositions positions() const { return {x_m, y_m, z_m}; }
};

}  // namespace walkersim

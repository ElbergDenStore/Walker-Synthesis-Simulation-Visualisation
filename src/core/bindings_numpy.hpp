#pragma once

#include <pybind11/numpy.h>

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <span>
#include <sstream>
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

/// One more than the largest 32-bit number: for `index_array` where no nearer limit is known.
constexpr std::size_t NO_LIMIT = std::size_t{1} << 31;

/// Refuses numbers that are not whole, or not from `smallest` to `count` - 1.
template <typename Number>
void check_indices(const char* name, std::span<const Number> numbers, std::int32_t smallest,
                   std::size_t count) {
  const double largest = static_cast<double>(count) - 1;
  for (const double number : numbers) {
    if (number >= smallest && number <= largest && number == std::trunc(number)) continue;
    std::ostringstream message;
    message << std::setprecision(15) << name << " holds " << number
            << ", but its numbers must be whole and from " << smallest << " to " << largest;
    throw std::invalid_argument(message.str());
  }
}

/// Reads places in an array, such as beam numbers, from a NumPy array or a list. The kernels do not check
/// them, so a number that is not whole, or not from `smallest` to `count` - 1, is refused here.
///
/// 32-bit integers, which is what the kernels return, are used without a copy. Others are checked before
/// they are converted: the conversion would turn 1.7 into 1, and 2^32 into 0.
inline IndexArray index_array(const char* name, const pybind11::object& values, std::int32_t smallest,
                              std::size_t count) {
  if (pybind11::isinstance<IndexArray>(values)) {
    const IndexArray indices = pybind11::reinterpret_borrow<IndexArray>(values);
    check_indices(name, as_span(indices), smallest, count);
    return indices;
  }
  const DoubleArray numbers = DoubleArray::ensure(values);
  if (!numbers) throw std::invalid_argument(std::string(name) + " must be an array of numbers");
  check_indices(name, as_span(numbers), smallest, count);
  return IndexArray(numbers);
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

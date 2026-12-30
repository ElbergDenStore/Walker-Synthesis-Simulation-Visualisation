#pragma once

#include <pybind11/numpy.h>

#include <cstddef>
#include <cstdint>
#include <span>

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

}  // namespace walkersim

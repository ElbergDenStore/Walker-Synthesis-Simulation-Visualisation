#pragma once

#include <array>

namespace walkersim {

/// x, y, z.
using Vector3 = std::array<double, 3>;

/// Three rows of three numbers.
using Matrix3 = std::array<Vector3, 3>;

inline double dot(const Vector3& a, const Vector3& b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

/// matrix * vector.
inline Vector3 multiply(const Matrix3& matrix, const Vector3& vector) {
  return {dot(matrix[0], vector), dot(matrix[1], vector), dot(matrix[2], vector)};
}

}  // namespace walkersim

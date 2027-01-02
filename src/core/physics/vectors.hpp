#pragma once

#include <array>
#include <cmath>

namespace walkersim {

/// x, y, z.
using Vector3 = std::array<double, 3>;

/// Three rows of three numbers.
using Matrix3 = std::array<Vector3, 3>;

inline double dot(const Vector3& a, const Vector3& b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

inline Vector3 cross(const Vector3& a, const Vector3& b) {
  return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
}

inline Vector3 add(const Vector3& a, const Vector3& b) { return {a[0] + b[0], a[1] + b[1], a[2] + b[2]}; }

/// a - b: the way from b to a.
inline Vector3 subtract(const Vector3& a, const Vector3& b) {
  return {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
}

inline Vector3 scale(double factor, const Vector3& a) {
  return {factor * a[0], factor * a[1], factor * a[2]};
}

/// The vector of length 1 in the same direction.
inline Vector3 unit(const Vector3& a) { return scale(1 / std::sqrt(dot(a, a)), a); }

/// matrix * vector.
inline Vector3 multiply(const Matrix3& matrix, const Vector3& vector) {
  return {dot(matrix[0], vector), dot(matrix[1], vector), dot(matrix[2], vector)};
}

inline Matrix3 transpose(const Matrix3& m) {
  return {{
      {m[0][0], m[1][0], m[2][0]},
      {m[0][1], m[1][1], m[2][1]},
      {m[0][2], m[1][2], m[2][2]},
  }};
}

/// left * right: first `right` is applied, then `left`.
inline Matrix3 multiply(const Matrix3& left, const Matrix3& right) {
  const Matrix3 columns = transpose(right);
  return transpose({multiply(left, columns[0]), multiply(left, columns[1]), multiply(left, columns[2])});
}

/// The matrix that gives a vector's coordinates in axes turned by this angle about z, from x towards y.
inline Matrix3 turn_axes_about_z(double angle_rad) {
  const double cosine = std::cos(angle_rad);
  const double sine = std::sin(angle_rad);
  return {{
      {cosine, sine, 0},
      {-sine, cosine, 0},
      {0, 0, 1},
  }};
}

}  // namespace walkersim

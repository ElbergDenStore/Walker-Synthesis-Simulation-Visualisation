#pragma once

/// How wrong the device can be, so that every cell it cannot decide is decided again in double precision.
///
/// visibility.cl computes how far a satellite stands above the elevation limit, in metres:
///
///     above = sight . up - s |sight|        sight = satellite - user,   s = sine of the limit
///
/// Single precision rounds the result of every operation by at most e = 2^-24 of its size (6e-8). With
/// D = |satellite| + |user|, the distances from the Earth's centre, |sight| is at most D, and the errors are:
///
///   what is rounded                                                            error, in units of e D
///   satellite and user, before they reach the device: moves the sight by e D             2
///   their difference: moves the sight by e |sight|                                       2
///   sight . up: the numbers of `up`, a product and two sums, so 4 roundings              4
///   |sight|: a square and two sums, halved by the root (1.5), and the root (6)           7.5
///   s, and its product with |sight|                                                      2
///   the last difference, of two lengths up to D                                          2
///                                                                                sum:   19.5
///
/// Moving the sight by some distance changes `sight . up` by at most that distance, and s |sight| as well:
/// hence the 2 in the first two rows. OpenCL C (section "Relative Error as ULPs", full profile) requires
/// sums, differences and products to be correctly rounded, and a root good to 3 units in the last place,
/// each of which is at most 2 e. A device that fuses a product and a sum rounds once less.
///
/// The bound is 20 instead of 19.5. The rest covers products of two errors (1e-6 of the bound) and the
/// rounding of the double precision kernel (1e-8 of it).
///
/// At 1000 km height D is 13 800 km, so the bound is 16 m: 0.0005 degrees at a slant range of 2000 km.
///
/// Satellites that no user can see are not sent to the device at all (machinery/nearby_satellites.hpp). The
/// bound has no part in that. The processor leaves them out, in double precision, and only if they are below
/// the limit for certain. So the count is right without them, and a cell need not be decided again because of
/// them, even if they are closer to the limit than the bound.
namespace walkersim::gpu {

constexpr double SINGLE_PRECISION_ROUNDING = 0x1p-24;

/// The largest error of `height_above_limit_m` in visibility.cl. The arguments are the largest distances of
/// a satellite and of a user from the Earth's centre.
constexpr double largest_error_m(double satellite_distance_m, double user_distance_m) {
  return 20 * SINGLE_PRECISION_ROUNDING * (satellite_distance_m + user_distance_m);
}

}  // namespace walkersim::gpu

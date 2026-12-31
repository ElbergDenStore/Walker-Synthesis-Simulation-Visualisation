#pragma once

#include <span>

/// How high the highest satellite of a constellation stands above a point on the ground, or the second
/// highest, or the third. This is what the proof that a constellation covers a band of latitudes evaluates,
/// many thousand times per constellation (src/walkersim/exact_coverage/worst_point.py).
///
/// Its twin is src/walkersim/reference/highest_satellite.py. The optional GPU part has it in
/// src/core/gpu/highest_satellite.cl.
namespace walkersim {

/// All satellites of a constellation on circular orbits of one radius, as a function of one angle, the phase:
/// how far every satellite has moved along its orbit. At phase t, satellite s is in the direction
///
///     now[s] cos t + later[s] sin t
///
/// from the Earth's centre. Both are unit vectors, in axes of which the third is the Earth's axis; `later` is
/// where the satellite is a quarter of an orbit after `now`.
struct SatellitePattern {
  double orbit_radius_m;
  std::span<const double> now_x, now_y, now_z;
  std::span<const double> later_x, later_y, later_z;
};

/// A point on the WGS84 ellipsoid (geodetic latitude) and a phase, in radians. The longitude is in the axes
/// of the pattern, which do not turn with the Earth.
struct PointAndPhase {
  double latitude;
  double longitude;
  double phase;
};

/// The largest rank that `sine_of_highest_satellite` takes. The memory it needs grows with this.
constexpr int LARGEST_RANK = 20;

/// The sine of the elevation of the satellite that stands highest above the point, from -1 to 1.
///
/// `rank` k, from 1 to LARGEST_RANK, asks for the k-th highest instead: at least k satellites are in view if
/// this one is. Satellites at the same elevation each count. If there are fewer than k, the missing ones
/// count as standing straight below, so the result is -1.
///
/// NaN if the elevation of any satellite is not a number, because then nothing is known about the order.
double sine_of_highest_satellite(const SatellitePattern& pattern, const PointAndPhase& point, int rank = 1);

}  // namespace walkersim

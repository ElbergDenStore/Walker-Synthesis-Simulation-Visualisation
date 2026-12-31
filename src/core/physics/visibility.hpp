#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <span>
#include <vector>

#include "physics/vectors.hpp"

/// Which satellites a user on the ground can see at one moment, and which of them serves it.
///
/// A satellite is visible at or above the minimum elevation, the angle above the user's horizon. The horizon
/// is perpendicular to the vertical of the WGS84 ellipsoid, not to the direction from the Earth's centre;
/// the two differ by up to 0.19 degrees. The nearest visible satellite serves the user. This is what
/// `compute_ue_row` in MATLAB's Constellation_simulator.m does.
///
/// If some satellites cannot serve because they do not reach the ground network (backhaul.hpp), the
/// functions are given the others only, the usable ones.
///
/// The rule itself is one function, `is_visible` in visibility.cpp. Its twin is the line that sets
/// `is_visible` in src/walkersim/reference/visibility.py; change both together.
/// The optional GPU part has it in src/core/gpu/visibility.cl.
/// The viewer has a copy of the rule for drawing footprints, in src/walkersim/plotting/viewer_geometry.py.
namespace walkersim {

/// A place on the ground and its local axes, all in Earth-fixed coordinates.
struct GroundUser {
  Vector3 position_m;
  Vector3 east;   ///< unit vector
  Vector3 north;  ///< unit vector
  Vector3 up;     ///< unit vector, along the ellipsoid's vertical
};

/// A user on the ellipsoid, or at a height above it. The latitude is geodetic.
GroundUser ground_user(double latitude_deg, double longitude_deg, double height_m = 0);

/// A ground station is a place like a user's, with a minimum elevation of its own.
struct GroundStation {
  GroundUser place;
  double min_elevation_deg;
};

/// Earth-fixed positions of all satellites at one time, one array per coordinate.
struct SatellitePositions {
  std::span<const double> x_m;
  std::span<const double> y_m;
  std::span<const double> z_m;
};

/// For each satellite: 1 if at least one of the stations sees it, else 0.
std::vector<std::uint8_t> satellites_seen_by_stations(const SatellitePositions& satellites,
                                                      std::span<const GroundStation> stations);

/// How many satellites each of the users sees.
std::vector<int> count_visible(const SatellitePositions& satellites, std::span<const GroundUser> users,
                               double min_elevation_deg);

/// A user who sees no usable satellite at one moment. The other two fields say why, and are about all
/// satellites, usable or not.
struct UncoveredUser {
  std::size_t ue;             ///< index from 0
  double best_elevation_deg;  ///< of the satellite that stands highest, which can be below the horizon
  int num_in_view;            ///< satellites at or above the limit, none of them usable
};

/// Of the users who see no usable satellite, the one whose highest satellite stands lowest. Of equal ones,
/// the first. Nothing if every user is covered. `usable` are those of the `satellites` that can serve.
///
/// So a user who sees no satellite at all comes before one who sees only unusable ones, and `num_in_view` is
/// above 0 only if every user has a satellite in view.
std::optional<UncoveredUser> find_deepest_gap(const SatellitePositions& satellites,
                                              const SatellitePositions& usable,
                                              std::span<const GroundUser> users, double min_elevation_deg);

/// Marks a user who sees no satellite.
constexpr std::int32_t NO_SATELLITE = -1;

/// What a user sees at one time. Without a visible satellite, the last three are NaN.
struct ServingSatellite {
  int num_visible = 0;
  int satellite = NO_SATELLITE;  ///< index from 0 of the nearest visible one
  double slant_range_m = std::numeric_limits<double>::quiet_NaN();
  double elevation_deg = std::numeric_limits<double>::quiet_NaN();
  double azimuth_deg = std::numeric_limits<double>::quiet_NaN();  ///< from north over east, 0 to 360
};

/// For each of the users: the number of visible satellites, and where the nearest of them stands. Of equally
/// near ones, the first.
std::vector<ServingSatellite> find_serving_satellites(const SatellitePositions& satellites,
                                                      std::span<const GroundUser> users,
                                                      double min_elevation_deg);

}  // namespace walkersim

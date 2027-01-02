#pragma once

#include <vector>

#include "physics/walker_elements.hpp"
#include "propagation/earth_frame.hpp"
#include "propagation/propagator.hpp"

namespace walkersim {

/// Two-body motion on circular orbits: the Earth as a point mass, nothing else.
class KeplerCpu : public Propagator {
 public:
  /// `orbits` are given in the inertial axes of `earth_frame` and hold at its epoch.
  KeplerCpu(const std::vector<CircularOrbit>& orbits, const EarthFrame& earth_frame);

  std::size_t num_sats() const override;

  void positions_ecef(std::span<const double> seconds_since_epoch,
                      std::span<double> positions_m) const override;

  /// The same positions before the Earth's rotation is applied: in the inertial axes of the
  /// Earth frame. Same layout as `positions_ecef`.
  void positions_inertial(std::span<const double> seconds_since_epoch, std::span<double> positions_m) const;

 private:
  /// An orbit in the form that makes a position cheap to compute.
  struct OrbitCircle {
    Vector3 to_ascending_node_m;  ///< from the Earth's centre to where the satellite crosses the equator
    Vector3 to_quarter_orbit_m;   ///< to where it is a quarter of an orbit later
    double start_angle_rad;       ///< from the ascending node, at the epoch
    double mean_motion_rad_s;     ///< angle covered per second
  };

  static OrbitCircle orbit_circle(const CircularOrbit& orbit);
  static Vector3 position_on_circle(const OrbitCircle& circle, double seconds_since_epoch);

  std::vector<OrbitCircle> circles_;
  EarthFrame earth_frame_;
};

}  // namespace walkersim

#pragma once

#include <SGP4.h>

#include <string>
#include <vector>

#include "physics/walker_elements.hpp"
#include "propagation/earth_frame.hpp"
#include "propagation/propagator.hpp"
#include "propagation/utc_epoch.hpp"

namespace walkersim {

/// The orbit and the satellite's place on it, averaged the way SGP4 averages it: without the variation of
/// several kilometres that the flattened Earth causes within each orbit. Angles are in TEME, SGP4's own
/// inertial axes (see `teme_to_ecef` in sgp4_cpu.cpp).
struct Sgp4MeanElements {
  double mean_motion_rad_s;  ///< Kozai's definition, as in two-line elements
  double eccentricity;
  double inclination_rad;
  double ascending_node_rad;
  double argument_of_perigee_rad;
  double mean_anomaly_rad;
};

/// The two lines of 69 characters in which orbits of real satellites are published.
struct TwoLineElement {
  std::string line1;
  std::string line2;
};

/// Reads designed orbits as SGP4 mean elements at `epoch`:
/// - The orbits are given in the inertial axes of `earth_frame`, which has the same epoch. They are turned
/// into
///   TEME, so that every satellite starts over the same place on the Earth as with `KeplerCpu`. From
///   `equator_of_date` that shifts the nodes only, all by the same angle. From `Iau2006` it changes the
///   inclinations too, by up to 0.14 degrees in 2025, because the Earth's axis has moved.
/// - The mean motion is Kepler's third law for the orbit radius.
/// - The eccentricity is 0 and the perigee is put at the satellite.
///
/// With `Iau2006` this is what MATLAB's Satellite Communications Toolbox does for a Walker constellation, up
/// to the perigee. SGP4 raises any eccentricity below 1e-6 to 1e-6, so even a circular orbit has a perigee.
/// Where it is put changes the positions by at most 4e-6 orbit radii, 30 m at 1000 km. In the toolbox it is
/// at the satellite for two in three satellites, and a quarter or half an orbit away for the others. The
/// pattern looks like the rounding error of an eccentricity that should be zero, so it is not copied here.
std::vector<Sgp4MeanElements> sgp4_mean_elements(const std::vector<CircularOrbit>& orbits,
                                                 const UtcEpoch& epoch, const EarthFrame& earth_frame);

/// SGP4, the orbit model behind two-line elements: the flattened Earth, air drag from two-line elements, and
/// for orbits longer than 225 minutes the Moon and the Sun. Computed by Vallado's code (third_party/sgp4)
/// with the WGS72 constants, the ones two-line elements are made with.
class Sgp4Cpu : public Propagator {
 public:
  /// `elements` hold at `epoch`. No air drag.
  Sgp4Cpu(const std::vector<Sgp4MeanElements>& elements, const UtcEpoch& epoch);

  /// Each two-line element holds at the date written in it; `epoch` is only where the seconds start.
  Sgp4Cpu(const std::vector<TwoLineElement>& elements, const UtcEpoch& epoch);

  std::size_t num_sats() const override;

  /// Throws std::runtime_error if SGP4 gives up on a satellite, for example because it has decayed.
  void positions_ecef(std::span<const double> seconds_since_epoch,
                      std::span<double> positions_m) const override;

  /// The same positions in TEME, SGP4's own inertial axes. Same layout as `positions_ecef`.
  void positions_teme(std::span<const double> seconds_since_epoch, std::span<double> positions_m) const;

 private:
  struct Satellite {
    elsetrec record;                ///< Vallado's structure: elements and everything derived from them
    double minutes_since_elements;  ///< from the date of the elements to the epoch of the propagator
  };

  std::vector<Satellite> satellites_;
  UtcEpoch epoch_;
};

}  // namespace walkersim

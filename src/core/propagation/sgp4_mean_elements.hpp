#pragma once

#include <vector>

#include "physics/walker_elements.hpp"
#include "propagation/earth_frame.hpp"
#include "propagation/utc_epoch.hpp"

namespace walkersim {

/// The orbit and the satellite's place on it, averaged the way SGP4 averages it: without the variation of
/// several kilometres that the flattened Earth causes within each orbit. Angles are in TEME, SGP4's own
/// inertial axes (teme.hpp).
struct Sgp4MeanElements {
  double mean_motion_rad_s;  ///< Kozai's definition, as in two-line elements
  double eccentricity;
  double inclination_rad;
  double ascending_node_rad;
  double argument_of_perigee_rad;
  double mean_anomaly_rad;
};

/// Reads designed orbits as SGP4 mean elements at `epoch`.
///
/// Angles: the orbits are given in the inertial axes of `earth_frame`, which has the same epoch. They are
/// turned into TEME, so that the averaged orbits lie over the Earth as those of `KeplerCpu` do. The
/// satellites do not start at quite the same places: SGP4 adds the variation within an orbit to the average.
/// At the epoch this moves the point below a satellite by up to 14 km and its height by up to 7.5 km, for
/// orbits between 500 and 1500 km.
///
/// From `equator_of_date` that shifts the nodes only, all by the same angle. From `Iau2006` it changes the
/// inclinations too, by up to 0.14 degrees in 2025, because the Earth's axis has moved.
///
/// Size and shape: the mean motion is Kepler's third law for the orbit radius, and the eccentricity is 0.
///
/// Perigee: at the satellite. SGP4 raises any eccentricity below 1e-6 to 1e-6, so even a circular orbit has a
/// perigee. Where it is put changes the positions by at most 4e-6 orbit radii, 30 m at 1000 km.
std::vector<Sgp4MeanElements> sgp4_mean_elements(const std::vector<CircularOrbit>& orbits,
                                                 const UtcEpoch& epoch, const EarthFrame& earth_frame);

}  // namespace walkersim

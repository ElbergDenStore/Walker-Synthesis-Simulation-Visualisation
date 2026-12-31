#pragma once

#include <span>
#include <vector>

#include "physics/visibility.hpp"
#include "physics/walker_elements.hpp"
#include "propagation/earth_frame.hpp"

namespace walkersim {

/// What one user sees at one time under many constellations that differ only in their inclination: for each
/// inclination, the elevation of the satellite that stands highest, in degrees.
///
/// `orbits` are the satellites of one of these constellations. For each inclination they are tilted about
/// their nodes and then simulated like any other constellation (kepler_cpu.hpp, visibility.hpp). A search
/// asks this about a place and a time at which one of the constellations has a gap, because the others often
/// have the same gap.
std::vector<double> best_elevations_deg(std::span<const CircularOrbit> orbits,
                                        std::span<const double> inclination_rad,
                                        const EarthFrame& earth_frame, const GroundUser& user,
                                        double seconds_since_epoch);

}  // namespace walkersim

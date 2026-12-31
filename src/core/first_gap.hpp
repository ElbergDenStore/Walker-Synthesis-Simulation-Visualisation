#pragma once

#include <cstddef>
#include <optional>

#include "simulate.hpp"

/// The search for a proof that a constellation does not cover its users all the time.
///
/// One user without a satellite at one time step is such a proof, so the search ends there. Coverage that has
/// to be continuous is checked this way, because most constellations that fail do so within a few time steps.
namespace walkersim {

/// A user without a visible satellite that can serve.
struct CoverageGap {
  std::size_t time_step;
  std::size_t ue;
  double best_elevation_deg;  ///< of the satellite that stood highest for this user, able to serve or not
  int num_in_view;            ///< satellites at or above the minimum elevation; none of them had backhaul
};

/// The gap at the earliest time step that has one. If several users are uncovered then, it is the one whose
/// highest satellite stands lowest, and of equal ones the first user. Nothing if there is no gap.
///
/// As in simulate.hpp, neither the number of threads nor the block size changes the answer.
std::optional<CoverageGap> find_first_gap(const Simulation& simulation);

}  // namespace walkersim

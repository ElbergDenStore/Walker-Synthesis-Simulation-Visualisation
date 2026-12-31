#pragma once

#include <cstddef>

#include "physics/backhaul.hpp"

namespace walkersim {

/// Refuses a backhaul with a link to a satellite that a constellation of `num_sats` does not have. The
/// kernels use the numbers of the satellites as places in their arrays and do not check them.
void check_links_exist(const Backhaul& backhaul, std::size_t num_sats);

}  // namespace walkersim

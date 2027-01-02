#pragma once

#include <SGP4.h>

#include <string>

#include "propagation/sgp4_mean_elements.hpp"
#include "propagation/utc_epoch.hpp"

/// The two ways to start Vallado's SGP4 code (third_party/sgp4). Both end in its structure `elsetrec`, which
/// holds the elements of one satellite and everything derived from them.
///
/// Both use the WGS72 constants, the ones two-line elements are made with.
namespace walkersim {

/// The two lines of 69 characters in which orbits of real satellites are published.
struct TwoLineElement {
  std::string line1;
  std::string line2;
};

/// The record holds at the date written in the lines. Throws std::invalid_argument if they do not look like a
/// two-line element.
elsetrec read_two_line_element(const TwoLineElement& element);

/// The record holds at `epoch`. No air drag.
elsetrec start_from_mean_elements(const Sgp4MeanElements& elements, const UtcEpoch& epoch);

}  // namespace walkersim

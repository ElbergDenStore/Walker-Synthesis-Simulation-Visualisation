#pragma once

#include <SGP4.h>

#include <vector>

#include "propagation/propagator.hpp"
#include "propagation/sgp4_mean_elements.hpp"
#include "propagation/sgp4_records.hpp"
#include "propagation/utc_epoch.hpp"

namespace walkersim {

/// SGP4, the orbit model behind two-line elements: the flattened Earth, air drag from two-line elements, and
/// for orbits longer than 225 minutes the Moon and the Sun. Computed by Vallado's code (sgp4_records.hpp).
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

  /// The same positions in TEME, SGP4's own inertial axes (teme.hpp). Same layout as `positions_ecef`.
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

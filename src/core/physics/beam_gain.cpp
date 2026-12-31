#include "physics/beam_gain.hpp"

#include "physics/array_pattern.hpp"
#include "physics/decibels.hpp"

namespace walkersim {

double EIRP_density_mW_Hz(const SatelliteBeams& beams, std::int32_t beam, const Direction& direction) {
  const double du = direction.u - beams.u_center[beam];
  const double dv = direction.v - beams.v_center[beam];
  const double field = array_factor(beams.num_elements_u, du) * array_factor(beams.num_elements_v, dv);

  // The angle from an element's normal: from the beam's centre if the elements face it, else from straight
  // down.
  const double exponent = beams.steering_loss_cos_exponent;
  const double element = beams.elements_face_beam ? element_gain(du, dv, exponent)
                                                  : element_gain(direction.u, direction.v, exponent);
  return unsteered_EIRP_density_mW_Hz(beams, beam) * (field * field) * element;
}

double unsteered_EIRP_density_mW_Hz(const SatelliteBeams& beams, std::int32_t beam) {
  const double EIRP_at_center_mW_Hz = from_dB(beams.EIRP_density_dBm_Hz[beam]);
  if (beams.elements_face_beam) return EIRP_at_center_mW_Hz;
  return EIRP_at_center_mW_Hz /
         element_gain(beams.u_center[beam], beams.v_center[beam], beams.steering_loss_cos_exponent);
}

}  // namespace walkersim

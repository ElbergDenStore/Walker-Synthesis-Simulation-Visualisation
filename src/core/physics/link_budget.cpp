#include "physics/link_budget.hpp"

#include <cmath>
#include <numbers>

#include "physics/constants.hpp"
#include "physics/decibels.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

constexpr double DBM_PER_DBW = 30;
constexpr double DB_HZ_PER_MHZ = 60;

/// 20 log10(4 pi d / wavelength), ITU-R P.525.
double free_space_path_loss_dB(double distance_m, double frequency_Hz) {
  return 2 * to_dB(4 * pi * distance_m * frequency_Hz / SPEED_OF_LIGHT_m_s);
}

/// What an array facing the zenith loses towards a satellite 90 - elevation degrees from its normal:
/// cos(angle)^1.5.
double zenith_array_steering_loss_dB(double elevation_deg) {
  const double cos_angle_from_zenith = std::sin(elevation_deg * RADIANS_PER_DEGREE);
  return -STEERING_LOSS_COS_EXPONENT * to_dB(cos_angle_from_zenith);
}

/// k (T_sky + (F - 1) 290 K), with Boltzmann's constant k and the noise figure F of the receiver.
double thermal_noise_density_dBm_Hz(double sky_temperature_K, double noise_figure_dB) {
  const double receiver_temperature_K = (from_dB(noise_figure_dB) - 1) * NOISE_REFERENCE_TEMPERATURE_K;
  return to_dB(BOLTZMANN_J_K * (sky_temperature_K + receiver_temperature_K)) + DBM_PER_DBW;
}

/// EIRP density spread over a sphere: PFD = EIRP / (4 pi d^2).
double power_flux_density_dBW_m2_MHz(double EIRP_density_dBm_Hz, double distance_m) {
  const double EIRP_density_dBW_MHz = EIRP_density_dBm_Hz - DBM_PER_DBW + DB_HZ_PER_MHZ;
  return EIRP_density_dBW_MHz - to_dB(4 * pi * distance_m * distance_m);
}

}  // namespace

void compute_link_budget(const Receiver& receiver, const LinkInputs& inputs, const LinkResults& results) {
  for (std::size_t cell = 0; cell < inputs.slant_range_m.size(); ++cell) {
    const double distance_m = inputs.slant_range_m[cell];
    const double carrier_EIRP_dBm_Hz = inputs.carrier_EIRP_density_dBm_Hz[cell];
    const double interference_EIRP_dBm_Hz = inputs.interference_EIRP_density_dBm_Hz[cell];

    const double path_loss_dB = free_space_path_loss_dB(distance_m, receiver.frequency_Hz);
    const double rx_steering_loss_dB = receiver.antenna.kind == RxAntenna::flat_array
                                           ? zenith_array_steering_loss_dB(inputs.elevation_deg[cell])
                                           : 0;
    const double total_loss_dB = path_loss_dB + inputs.atmospheric_loss_dB[cell] + rx_steering_loss_dB;

    // The interference is given as if the serving satellite sent it, so it has the losses of the carrier.
    const double carrier_dBm_Hz = carrier_EIRP_dBm_Hz + receiver.antenna.gain_dBi - total_loss_dB;
    const double interference_dBm_Hz = interference_EIRP_dBm_Hz + receiver.antenna.gain_dBi - total_loss_dB;
    const double noise_dBm_Hz =
        thermal_noise_density_dBm_Hz(inputs.sky_temperature_K[cell], receiver.noise_figure_dB);

    results.path_loss_dB[cell] = path_loss_dB;
    results.rx_steering_loss_dB[cell] = rx_steering_loss_dB;
    results.total_loss_dB[cell] = total_loss_dB;
    results.PFD_dBW_m2_MHz[cell] = power_flux_density_dBW_m2_MHz(carrier_EIRP_dBm_Hz, distance_m);
    results.carrier_density_dBm_Hz[cell] = carrier_dBm_Hz;
    results.noise_density_dBm_Hz[cell] = noise_dBm_Hz;
    results.SNR_dB[cell] = carrier_dBm_Hz - noise_dBm_Hz;
    results.interference_density_dBm_Hz[cell] = interference_dBm_Hz;
    results.SIR_dB[cell] = carrier_dBm_Hz - interference_dBm_Hz;
    results.SINR_dB[cell] = carrier_dBm_Hz - to_dB(from_dB(interference_dBm_Hz) + from_dB(noise_dBm_Hz));
  }
}

}  // namespace walkersim

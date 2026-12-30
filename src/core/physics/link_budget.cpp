#include "physics/link_budget.hpp"

#include <cmath>
#include <limits>
#include <numbers>

#include "physics/constants.hpp"

namespace walkersim {

using std::numbers::pi;

namespace {

constexpr double SPEED_OF_LIGHT_m_s = 299792458.0;
constexpr double BOLTZMANN_J_K =
    1.38e-23;  // rounded, as in MATLAB; the exact value gives 0.002 dB more noise
constexpr double NOISE_REFERENCE_TEMPERATURE_K = 290;
constexpr double STEERING_LOSS_COS_EXPONENT = 1.5;

constexpr double DBM_PER_DBW = 30;
constexpr double DB_HZ_PER_MHZ = 60;

double from_dB(double value_dB) { return std::pow(10, value_dB / 10); }
double to_dB(double value) { return 10 * std::log10(value); }

/// (4 pi d / wavelength)^2, ITU-R P.525.
double free_space_path_loss_dB(double distance_m, double frequency_Hz) {
  return 2 * to_dB(4 * pi * distance_m * frequency_Hz / SPEED_OF_LIGHT_m_s);
}

/// What an array facing the zenith loses towards a satellite 90 - elevation degrees from its normal:
/// cos(angle)^1.5.
double steering_loss_dB(double elevation_deg) {
  const double cos_angle_from_zenith = std::sin(elevation_deg * RADIANS_PER_DEGREE);
  return -STEERING_LOSS_COS_EXPONENT * to_dB(cos_angle_from_zenith);
}

/// k (T_sky + (F - 1) 290 K), with the noise figure F of the receiver.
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

void compute_link_budget(const Receiver& receiver, bool interference_ignored, const LinkInputs& inputs,
                         const LinkResults& results) {
  for (std::size_t cell = 0; cell < inputs.slant_range_m.size(); ++cell) {
    const double distance_m = inputs.slant_range_m[cell];
    const double carrier_EIRP = inputs.carrier_EIRP_density_dBm_Hz[cell];
    const double interference_EIRP = inputs.interference_EIRP_density_dBm_Hz[cell];

    const double path_loss = free_space_path_loss_dB(distance_m, receiver.frequency_Hz);
    const double rx_steering_loss =
        receiver.has_steering_loss ? steering_loss_dB(inputs.elevation_deg[cell]) : 0;
    const double total_loss = path_loss + inputs.atmospheric_loss_dB[cell] + rx_steering_loss;

    // Interference comes from the same satellite, so it has the same losses and receive gain as the carrier.
    const double carrier = carrier_EIRP + receiver.gain_dBi - total_loss;
    const double interference = interference_EIRP + receiver.gain_dBi - total_loss;
    const double noise =
        thermal_noise_density_dBm_Hz(inputs.sky_temperature_K[cell], receiver.noise_figure_dB);

    results.path_loss_dB[cell] = path_loss;
    results.rx_steering_loss_dB[cell] = rx_steering_loss;
    results.total_loss_dB[cell] = total_loss;
    results.PFD_dBW_m2_MHz[cell] = power_flux_density_dBW_m2_MHz(carrier_EIRP, distance_m);
    results.carrier_density_dBm_Hz[cell] = carrier;
    results.noise_density_dBm_Hz[cell] = noise;
    results.SNR_dB[cell] = carrier - noise;

    if (interference_ignored) {
      results.interference_density_dBm_Hz[cell] = -std::numeric_limits<double>::infinity();
      results.SIR_dB[cell] = std::numeric_limits<double>::quiet_NaN();
      results.SINR_dB[cell] = carrier - noise;
    } else {
      results.interference_density_dBm_Hz[cell] = interference;
      results.SIR_dB[cell] = carrier - interference;
      results.SINR_dB[cell] = carrier - to_dB(from_dB(interference) + from_dB(noise));
    }
  }
}

}  // namespace walkersim

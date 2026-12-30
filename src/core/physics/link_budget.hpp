#pragma once

#include <span>

/// The downlink budget from the EIRP density towards a user to SNR, SIR and SINR, all per Hz of bandwidth.
///
/// It is the budget of 3GPP TR 38.821, without scintillation loss, as in MATLAB's link_calc_matrix.m. Each
/// element of the arrays is one user at one time.
namespace walkersim {

struct Receiver {
  double frequency_Hz;
  double gain_dBi;  ///< along the antenna's normal
  double noise_figure_dB;
  bool has_steering_loss;  ///< a flat array facing the zenith; false: the antenna turns to the satellite
};

/// One element per user and time in every array. Where there is no link, the EIRP densities, the range and
/// the elevation are NaN. Everything computed from them is then NaN too; the noise density is not.
struct LinkInputs {
  std::span<const double> carrier_EIRP_density_dBm_Hz;  ///< towards the user, from compute_beam_signals
  std::span<const double> interference_EIRP_density_dBm_Hz;
  std::span<const double> slant_range_m;
  std::span<const double> elevation_deg;
  std::span<const double> atmospheric_loss_dB;
  std::span<const double> sky_temperature_K;  ///< noise temperature the antenna picks up
};

/// Densities are those the receiver sees, behind its antenna.
struct LinkResults {
  std::span<double> path_loss_dB;
  std::span<double> rx_steering_loss_dB;
  std::span<double> total_loss_dB;   ///< path, atmosphere and steering at the receiver
  std::span<double> PFD_dBW_m2_MHz;  ///< of the carrier on the ground, without atmospheric loss
  std::span<double> carrier_density_dBm_Hz;
  std::span<double> interference_density_dBm_Hz;
  std::span<double> noise_density_dBm_Hz;
  std::span<double> SNR_dB;
  std::span<double> SIR_dB;
  std::span<double> SINR_dB;
};

/// If interference is ignored, its density is minus infinity everywhere, the SIR is NaN, and the SINR is the
/// SNR.
void compute_link_budget(const Receiver& receiver, bool interference_ignored, const LinkInputs& inputs,
                         const LinkResults& results);

}  // namespace walkersim

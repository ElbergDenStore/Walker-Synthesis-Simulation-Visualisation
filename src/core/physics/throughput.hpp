#pragma once

#include <cstddef>
#include <cstdint>
#include <span>

/// Throughput of each user from the SINR and the number of users that share the beam, as in MATLAB's
/// calculate_throughput_matrix.m.
namespace walkersim {

/// For each user and time, how many users the same beam of the same satellite serves at that time, the user
/// included. 0 where the beam or the satellite is negative (NO_BEAM, NO_SATELLITE), which means no link.
///
/// All arrays are [ue, time], the times of one user next to each other.
void count_users_in_beam(std::span<const std::int32_t> serving_satellite,
                         std::span<const std::int32_t> serving_beam, std::size_t num_ues,
                         std::span<std::int32_t> users_in_beam);

/// Spectral efficiency as a function of the SINR: a log2(1 + SINR / b).
///
/// a = 1 and b = 0 dB are the Shannon limit. Mogensen et al., "LTE Capacity Compared to the Shannon Bound",
/// VTC2007-Spring, fit an LTE link with other values; the caller passes a = 0.56 and b = 2 dB for it.
struct SpectralEfficiency {
  double bandwidth_efficiency;  ///< a
  double SINR_efficiency_dB;    ///< b
};

/// Throughput of each user: an equal share of the beam's bandwidth times the spectral efficiency. 0 where the
/// SINR is NaN, which means no link. `bandwidth_Hz` is what one beam transmits, whatever the reuse factor.
void compute_throughput(std::span<const double> SINR_dB, std::span<const std::int32_t> users_sharing,
                        double bandwidth_Hz, const SpectralEfficiency& efficiency,
                        std::span<double> throughput_bit_s);

}  // namespace walkersim

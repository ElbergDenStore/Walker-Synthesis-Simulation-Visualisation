"""Throughput of each user: the readable twin of physics/throughput.cpp.

Source: calculate_throughput_matrix.m. Arrays are `[ue, time]`.
"""

import numpy as np

from walkersim.config import LinkConfig
from walkersim.constants import (
    MODIFIED_SHANNON_BANDWIDTH_EFFICIENCY,
    MODIFIED_SHANNON_SINR_EFFICIENCY_dB,
)
from walkersim.link.result_types import Throughput


def throughput(
    link: LinkConfig, SINR_dB: np.ndarray, serving_satellite: np.ndarray, serving_beam: np.ndarray
) -> Throughput:
    """Return each user's throughput; without a link (a SINR of NaN) it is 0.

    Every beam has the whole `link.bandwidth_Hz`, whatever the frequency reuse factor. With
    `link.share_bandwidth`, the users of a beam get equal parts of it.
    """
    spectral_efficiency = modified_shannon_bit_s_Hz if link.use_modified_shannon else shannon_bit_s_Hz
    users = users_in_beam(serving_satellite, serving_beam)
    users_sharing = np.maximum(users, 1) if link.share_bandwidth else 1
    bandwidth_per_user_Hz = link.bandwidth_Hz / users_sharing
    return Throughput(
        throughput_bit_s=np.where(np.isnan(SINR_dB), 0, bandwidth_per_user_Hz * spectral_efficiency(SINR_dB)),
        users_in_beam=users,
    )


def shannon_bit_s_Hz(SINR_dB: np.ndarray) -> np.ndarray:
    """Return the Shannon limit of the spectral efficiency, log2(1 + SINR)."""
    return np.log2(1 + 10 ** (SINR_dB / 10))


def modified_shannon_bit_s_Hz(SINR_dB: np.ndarray) -> np.ndarray:
    """Return an achievable spectral efficiency, 0.56 log2(1 + SINR / 2 dB).

    Mogensen et al., "LTE Capacity Compared to the Shannon Bound", VTC2007-Spring: the factor stands for
    overhead, the 2 dB for the distance of real codes from the limit.
    """
    return MODIFIED_SHANNON_BANDWIDTH_EFFICIENCY * shannon_bit_s_Hz(
        SINR_dB - MODIFIED_SHANNON_SINR_EFFICIENCY_dB
    )


def users_in_beam(serving_satellite: np.ndarray, serving_beam: np.ndarray) -> np.ndarray:
    """Count for each user and time the users with the same satellite and beam; 0 without a link."""
    has_link = (serving_satellite >= 0) & (serving_beam >= 0)
    users = np.zeros(serving_beam.shape, dtype=np.int32)
    for time in range(serving_beam.shape[1]):
        satellite, beam = serving_satellite[:, time], serving_beam[:, time]
        # Compare every user (row) with every user (column).
        same_satellite = satellite[:, None] == satellite[None, :]
        same_beam = beam[:, None] == beam[None, :]
        num_sharing = (same_satellite & same_beam).sum(axis=1)
        users[:, time] = np.where(has_link[:, time], num_sharing, 0)
    return users

#pragma once

#include <span>

/// Atmospheric loss and sky temperature from a precomputed ITU-R P.618 table.
namespace walkersim {

/// A table over latitude, longitude and elevation. Each axis rises strictly and has at least two points; its
/// spacing may vary. Values are stored as [latitude, longitude, elevation], elevation changing fastest.
struct AtmosphereTable {
  std::span<const double> latitude_deg;
  std::span<const double> longitude_deg;
  std::span<const double> elevation_deg;
  std::span<const double> attenuation_dB;
  std::span<const double> sky_temperature_K;
};

/// Interpolates the table for every UE and time, linearly along each of the three axes (trilinear), as
/// `interpolate_p618_lut_simple` in MATLAB's link_calc_matrix.m does.
///
/// Outside the table a coordinate is moved to the nearest end of its axis, without extrapolation: an
/// elevation of 5 degrees gets the value at 10 degrees if the table starts there. A NaN coordinate is moved
/// to the first point of its axis. So a cell without a link, whose elevation is NaN, still gets a finite
/// result: that of the lowest elevation. The caller decides how far outside a UE may lie; this function does
/// not check.
///
/// `ue_latitude_deg` and `ue_longitude_deg` hold one value per UE. `elevation_deg` and the two outputs are
/// [ue, time].
void look_up_atmosphere(const AtmosphereTable& table, std::span<const double> ue_latitude_deg,
                        std::span<const double> ue_longitude_deg, std::span<const double> elevation_deg,
                        std::span<double> attenuation_dB, std::span<double> sky_temperature_K);

}  // namespace walkersim

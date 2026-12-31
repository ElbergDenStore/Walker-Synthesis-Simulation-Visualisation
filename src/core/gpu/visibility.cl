// How many satellites every user sees, on an OpenCL device in single precision.
//
// The rule is that of `is_visible` in physics/visibility.cpp: a satellite is visible at or above the minimum
// elevation. The sine of the elevation is (height above the horizon) / (slant range), so
//
//     height above the horizon - sine of the limit * slant range  >=  0.
//
// The left side is a length: how far the satellite stands above the limit, in metres. visibility.cpp compares
// the squares instead, which spares it the root. Here the length itself is needed, because the error of
// single precision is known as a length (single_precision.hpp): a satellite closer to the limit than that
// error could be on either side of it.

// A cell with such a satellite. The processor counts it again in double precision.
// The same value is in visibility_counter.hpp.
constant int UNDECIDED = -1;

// Written out, because OpenCL leaves the accuracy of its own dot() to the device. The error bound counts the
// roundings of this formula.
float dot_product(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

float height_above_limit_m(float3 satellite_m, float3 user_m, float3 up, float sine_limit) {
  const float3 sight_m = satellite_m - user_m;
  const float height_above_horizon_m = dot_product(sight_m, up);
  const float slant_range_m = sqrt(dot_product(sight_m, sight_m));
  return height_above_horizon_m - sine_limit * slant_range_m;
}

// Runs once for every user and time step. Vectors have a fourth, unused number, as OpenCL wants them.
kernel void count_visible(global const float4* satellites_m,  // [time, satellite], Earth-fixed
                          global const int* num_usable,       // [time], satellites that can serve
                          const int num_sats,                 // places per time step in satellites_m
                          global const float4* users_m,       // [ue], Earth-fixed
                          global const float4* users_up,      // [ue], unit vector
                          const float sine_limit, const float largest_error_m,
                          global int* num_visible)  // [time, ue]
{
  const size_t ue = get_global_id(0);
  const size_t step = get_global_id(1);
  const float3 user_m = users_m[ue].xyz;
  const float3 up = users_up[ue].xyz;

  int count = 0;
  int num_too_close = 0;
  for (int sat = 0; sat < num_usable[step]; ++sat) {
    const float3 satellite_m = satellites_m[step * num_sats + sat].xyz;
    const float above_m = height_above_limit_m(satellite_m, user_m, up, sine_limit);
    count += above_m >= 0 ? 1 : 0;
    num_too_close += fabs(above_m) > largest_error_m ? 0 : 1;
  }
  num_visible[step * get_global_size(0) + ue] = num_too_close == 0 ? count : UNDECIDED;
}

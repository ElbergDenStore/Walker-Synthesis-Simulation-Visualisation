// Which satellite stands highest above a point, on an OpenCL device in single precision.
//
// The device only names the satellite. The processor computes its elevation in double precision, with the
// formula of physics/highest_satellite.cpp. If the runner-up is so close that single precision could confuse
// the two, the device names none, and the processor looks at all satellites. How close that is: `closest`,
// from single_precision.hpp.
//
// All lengths are in units of the orbit radius, so a satellite's position is a unit vector.

// The answer for a point where two satellites are too close. The same value is in
// highest_satellite_finder.hpp.
constant int UNDECIDED = -1;

// Written out, because OpenCL leaves the accuracy of its own dot() to the device. The error bound counts the
// roundings of this formula.
float dot_product(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

// Runs once for every point. A point can belong to any of several constellations, whose satellites follow
// each other in `now` and `later`.
kernel void find_highest(
    global const float4* now,       // [satellite], unit vector at phase 0
    global const float4* later,     // [satellite], a quarter of an orbit after that
    global const int2* satellites,  // [point], first satellite, and the one after the last
    global const float4* point,     // [point], position, and the cosine of the phase
    global const float4* up,        // [point], the vertical, and the sine of the phase
    const float closest,
    global int* highest)  // [point], counted within the constellation
{
  const size_t i = get_global_id(0);
  const float3 position = point[i].xyz;
  const float3 vertical = up[i].xyz;
  const float cos_phase = point[i].w;
  const float sin_phase = up[i].w;

  int best = UNDECIDED;
  float best_sine = -2;  // below every sine
  float second_sine = -2;
  for (int sat = satellites[i].x; sat < satellites[i].y; ++sat) {
    const float3 sight = cos_phase * now[sat].xyz + sin_phase * later[sat].xyz - position;
    const float sine = dot_product(sight, vertical) / sqrt(dot_product(sight, sight));
    if (sine > best_sine) {
      second_sine = best_sine;
      best_sine = sine;
      best = sat - satellites[i].x;
    } else if (sine > second_sine) {
      second_sine = sine;
    }
  }
  highest[i] = best_sine - second_sine > closest ? best : UNDECIDED;
}

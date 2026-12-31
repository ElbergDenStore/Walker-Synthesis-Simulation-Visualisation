#include "gpu/visibility_counter.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>

#include "gpu/single_precision.hpp"
#include "machinery/nearby_satellites.hpp"
#include "physics/constants.hpp"

namespace walkersim::gpu {

namespace {

cl_float4 to_single(const Vector3& vector) {
  return {{static_cast<float>(vector[0]), static_cast<float>(vector[1]), static_cast<float>(vector[2]), 0}};
}

double distance_from_center(const Vector3& position) { return std::sqrt(dot(position, position)); }

/// Memory of the device that a kernel only reads, filled with these values.
template <typename Value>
cl::Buffer copy_to_device(const cl::Context& context, std::vector<Value>& values) {
  return {context, CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR, values.size() * sizeof(Value), values.data()};
}

/// The driver compiles the kernel for this device. Options that trade accuracy for speed
/// (-cl-fast-relaxed-math) must stay out: the error bound relies on the accuracy that OpenCL guarantees.
cl::Program compile(const cl::Context& context, const cl::Device& device) {
  cl::Program program(context, VISIBILITY_SOURCE);
  try {
    program.build(device);
  } catch (const cl::Error&) {
    throw std::runtime_error("the OpenCL driver could not compile visibility.cl:\n" +
                             program.getBuildInfo<CL_PROGRAM_BUILD_LOG>(device));
  }
  return program;
}

}  // namespace

VisibilityCounter::VisibilityCounter(const cl::Device& device, std::span<const GroundUser> users,
                                     double min_elevation_deg, std::size_t max_steps_per_block)
    : context_(device),
      queue_(context_, device),
      count_visible_(compile(context_, device), "count_visible"),
      users_(users),
      min_elevation_deg_(min_elevation_deg),
      largest_user_distance_m_(0),
      sine_limit_(static_cast<float>(std::sin(min_elevation_deg * RADIANS_PER_DEGREE))),
      num_visible_(max_steps_per_block * users.size()) {
  std::vector<cl_float4> users_m, users_up;
  for (const GroundUser& user : users) {
    users_m.push_back(to_single(user.position_m));
    users_up.push_back(to_single(user.up));
    largest_user_distance_m_ = std::max(largest_user_distance_m_, distance_from_center(user.position_m));
  }
  users_m_ = copy_to_device(context_, users_m);
  users_up_ = copy_to_device(context_, users_up);
  num_visible_on_device_ =
      cl::Buffer(context_, CL_MEM_WRITE_ONLY, num_visible_.size() * sizeof(std::int32_t));
}

std::span<const std::int32_t> VisibilityCounter::count(const UsableSatellites& usable) {
  const std::size_t num_steps = usable.steps.size();
  std::vector<cl_float4> positions_m(num_steps * usable.num_sats);
  std::vector<cl_int> num_nearby(num_steps);
  NearbySatellites nearby(usable, users_, min_elevation_deg_);
  for (std::size_t row = 0; row < num_steps; ++row) {
    const SatellitePositions satellites = nearby.at(usable.steps.begin + row).positions;
    num_nearby[row] = static_cast<cl_int>(satellites.x_m.size());
    for (std::size_t sat = 0; sat < satellites.x_m.size(); ++sat) {
      positions_m[row * usable.num_sats + sat] =
          to_single({satellites.x_m[sat], satellites.y_m[sat], satellites.z_m[sat]});
    }
  }

  const cl::Buffer satellites_m = copy_to_device(context_, positions_m);
  const cl::Buffer num_nearby_on_device = copy_to_device(context_, num_nearby);
  const double error_m = largest_error_m(usable.distance_from_center.largest_m, largest_user_distance_m_);
  count_visible_(cl::EnqueueArgs(queue_, cl::NDRange(users_.size(), num_steps)), satellites_m,
                 num_nearby_on_device, static_cast<cl_int>(usable.num_sats), users_m_, users_up_, sine_limit_,
                 static_cast<float>(error_m), num_visible_on_device_);

  const std::span<std::int32_t> result = std::span(num_visible_).first(num_steps * users_.size());
  queue_.enqueueReadBuffer(num_visible_on_device_, CL_TRUE, 0, result.size_bytes(), result.data());
  return result;
}

}  // namespace walkersim::gpu

#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "gpu/opencl.hpp"
#include "machinery/usable_satellites.hpp"
#include "physics/visibility.hpp"

namespace walkersim::gpu {

/// Text of visibility.cl.
extern const char* const VISIBILITY_SOURCE;

/// Stands in the place of a count that single precision cannot be trusted with. The same value is in
/// visibility.cl.
constexpr std::int32_t UNDECIDED = -1;

/// Runs visibility.cl on one device, for the same users and block after block of time steps. All memory and
/// queues of the device are in here.
///
/// At each time step the device gets one list of satellites for all users: those that somebody among them has
/// a chance of seeing (machinery/nearby_satellites.hpp).
class VisibilityCounter {
 public:
  /// The users must outlive the counter.
  VisibilityCounter(const cl::Device& device, std::span<const GroundUser> users, double min_elevation_deg,
                    std::size_t max_steps_per_block);

  /// The number of usable satellites that each user sees, [time, ue], or UNDECIDED. Valid until the next
  /// call.
  std::span<const std::int32_t> count(const UsableSatellites& usable);

 private:
  /// The arguments of `count_visible` in visibility.cl, in its order.
  using CountVisible = cl::KernelFunctor<cl::Buffer, cl::Buffer, cl_int, cl::Buffer, cl::Buffer, cl_float,
                                         cl_float, cl::Buffer>;

  cl::Context context_;
  cl::CommandQueue queue_;
  CountVisible count_visible_;

  std::span<const GroundUser> users_;
  double min_elevation_deg_;
  double largest_user_distance_m_;  ///< from the Earth's centre
  float sine_limit_;
  cl::Buffer users_m_, users_up_;
  cl::Buffer num_visible_on_device_;
  std::vector<std::int32_t> num_visible_;
};

}  // namespace walkersim::gpu

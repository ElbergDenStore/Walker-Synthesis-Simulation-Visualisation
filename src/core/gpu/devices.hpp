#pragma once

#include <string>
#include <vector>

#include "gpu/opencl.hpp"

namespace walkersim::gpu {

/// What a person needs to know to choose a device.
struct DeviceDescription {
  std::string name;
  std::string platform;  ///< the driver's OpenCL implementation
  std::string driver_version;
  bool is_gpu;  ///< false for an OpenCL implementation that runs on the processor
  bool has_double_precision;
};

/// All OpenCL devices of this machine, in the order in which the drivers report them. Empty without a driver.
std::vector<cl::Device> find_devices();

DeviceDescription describe(const cl::Device& device);

}  // namespace walkersim::gpu

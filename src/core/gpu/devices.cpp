#include "gpu/devices.hpp"

namespace walkersim::gpu {

std::vector<cl::Device> find_devices() {
  std::vector<cl::Platform> platforms;
  try {
    cl::Platform::get(&platforms);
  } catch (const cl::Error&) {
    return {};  // OpenCL reports "no driver installed" as an error
  }
  std::vector<cl::Device> devices;
  for (const cl::Platform& platform : platforms) {
    std::vector<cl::Device> of_platform;
    try {
      platform.getDevices(CL_DEVICE_TYPE_ALL, &of_platform);
    } catch (const cl::Error&) {
      continue;  // a driver without a device for it, which is an error as well
    }
    devices.insert(devices.end(), of_platform.begin(), of_platform.end());
  }
  return devices;
}

DeviceDescription describe(const cl::Device& device) {
  const cl::Platform platform(device.getInfo<CL_DEVICE_PLATFORM>());
  return {
      .name = device.getInfo<CL_DEVICE_NAME>(),
      .platform = platform.getInfo<CL_PLATFORM_NAME>(),
      .driver_version = device.getInfo<CL_DRIVER_VERSION>(),
      .is_gpu = (device.getInfo<CL_DEVICE_TYPE>() & CL_DEVICE_TYPE_GPU) != 0,
      .has_double_precision = device.getInfo<CL_DEVICE_DOUBLE_FP_CONFIG>() != 0,
  };
}

}  // namespace walkersim::gpu

#pragma once

#include <vector>

#include "gpu/opencl.hpp"

/// What every kernel here needs: the compiled program, and memory of the device.
namespace walkersim::gpu {

/// The driver compiles the text of a .cl file for this device. Options that trade accuracy for speed
/// (-cl-fast-relaxed-math) must stay out: the error bounds rely on the accuracy that OpenCL guarantees.
cl::Program compile(const cl::Context& context, const cl::Device& device, const char* source);

/// Memory of the device that a kernel only reads, filled with these values.
template <typename Value>
cl::Buffer copy_to_device(const cl::Context& context, std::vector<Value>& values) {
  return {context, CL_MEM_READ_ONLY | CL_MEM_COPY_HOST_PTR, values.size() * sizeof(Value), values.data()};
}

}  // namespace walkersim::gpu

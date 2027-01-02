#include "gpu/program.hpp"

#include <stdexcept>
#include <string>

namespace walkersim::gpu {

cl::Program compile(const cl::Context& context, const cl::Device& device, const char* source) {
  cl::Program program(context, source);
  try {
    program.build(device);
  } catch (const cl::Error&) {
    throw std::runtime_error("the OpenCL driver could not compile a kernel:\n" +
                             program.getBuildInfo<CL_PROGRAM_BUILD_LOG>(device));
  }
  return program;
}

}  // namespace walkersim::gpu

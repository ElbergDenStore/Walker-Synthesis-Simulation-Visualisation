#pragma once

/// The OpenCL C++ interface (Ubuntu: ocl-icd-opencl-dev), set up the same way for every file here: failures
/// are exceptions, and version 1.2 is enough, which every GPU driver has.
#define CL_HPP_ENABLE_EXCEPTIONS
#define CL_HPP_MINIMUM_OPENCL_VERSION 120
#define CL_HPP_TARGET_OPENCL_VERSION 120
#include <CL/opencl.hpp>

cmake_minimum_required(VERSION 3.25)

# The version is written once, in pyproject.toml.
file(STRINGS pyproject.toml version_line REGEX "^version = " LIMIT_COUNT 1)
string(REGEX MATCH "[0-9]+\\.[0-9]+\\.[0-9]+" package_version "${version_line}")
project(walkersim VERSION ${package_version} LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# pybind11 is a Python package: ask the Python that will import the module where it is.
find_package(Python 3.11 REQUIRED COMPONENTS Interpreter Development.Module)
execute_process(
  COMMAND "${Python_EXECUTABLE}" -m pybind11 --cmakedir
  OUTPUT_VARIABLE pybind11_DIR
  OUTPUT_STRIP_TRAILING_WHITESPACE
  COMMAND_ERROR_IS_FATAL ANY)
find_package(pybind11 CONFIG REQUIRED)
find_package(Threads REQUIRED)

# Astronomical routines (precession, nutation, Earth rotation), unchanged C code: third_party/erfa/README.md.
file(GLOB erfa_sources CONFIGURE_DEPENDS third_party/erfa/*.c)
add_library(erfa STATIC ${erfa_sources})
target_include_directories(erfa SYSTEM PUBLIC third_party/erfa)
set_target_properties(erfa PROPERTIES POSITION_INDEPENDENT_CODE ON C_VISIBILITY_PRESET hidden)

# The SGP4 orbit propagator, unchanged C++ code: third_party/sgp4/README.md.
add_library(sgp4 STATIC third_party/sgp4/SGP4.cpp)
target_include_directories(sgp4 SYSTEM PUBLIC third_party/sgp4)
set_target_properties(sgp4 PROPERTIES POSITION_INDEPENDENT_CODE ON CXX_VISIBILITY_PRESET hidden)
target_compile_options(sgp4 PRIVATE -w) # its warnings cannot be acted on: the code stays unchanged

# Every .cpp file under src/core is part of the module; a new file is picked up by the next build.
# Those under src/core/gpu are not: they need OpenCL and make a module of their own, below.
file(GLOB_RECURSE core_sources CONFIGURE_DEPENDS src/core/*.cpp)
list(FILTER core_sources EXCLUDE REGEX "/src/core/gpu/")
pybind11_add_module(_core ${core_sources})
target_include_directories(_core PRIVATE src/core)
target_compile_options(_core PRIVATE -Wall -Wextra)
target_compile_definitions(_core PRIVATE WALKERSIM_VERSION="${PROJECT_VERSION}")
target_link_libraries(_core PRIVATE Threads::Threads erfa sgp4)

# Into the package: src/walkersim for `make`, the wheel for `uv build`.
install(TARGETS _core LIBRARY DESTINATION walkersim)

# The optional module walkersim._gpu (docs/gpu.md). `_core` is the same with and without it.
option(WALKERSIM_GPU "Also build walkersim._gpu, which needs OpenCL" OFF)
if(WALKERSIM_GPU)
  find_package(OpenCL REQUIRED)

  # The kernels stay files of their own; their texts become strings in the module.
  set(kernel_files src/core/gpu/visibility.cl src/core/gpu/highest_satellite.cl)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${kernel_files})
  file(READ src/core/gpu/visibility.cl visibility_source)
  file(READ src/core/gpu/highest_satellite.cl highest_satellite_source)
  configure_file(src/core/gpu/kernel_sources.cpp.in gpu/kernel_sources.cpp @ONLY)

  file(GLOB gpu_sources CONFIGURE_DEPENDS src/core/gpu/*.cpp)
  set(shared_sources ${core_sources})
  list(FILTER shared_sources EXCLUDE REGEX "/bindings.cpp$") # the start of the module _core
  pybind11_add_module(_gpu ${shared_sources} ${gpu_sources} "${CMAKE_CURRENT_BINARY_DIR}/gpu/kernel_sources.cpp")
  target_include_directories(_gpu PRIVATE src/core)
  target_compile_options(_gpu PRIVATE -Wall -Wextra)
  target_link_libraries(_gpu PRIVATE Threads::Threads erfa sgp4 OpenCL::OpenCL)
  target_compile_definitions(_gpu PRIVATE WALKERSIM_VERSION="${PROJECT_VERSION}")
  install(TARGETS _gpu LIBRARY DESTINATION walkersim)
endif()

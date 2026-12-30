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
file(GLOB_RECURSE core_sources CONFIGURE_DEPENDS src/core/*.cpp)
pybind11_add_module(_core ${core_sources})
target_include_directories(_core PRIVATE src/core)
target_compile_options(_core PRIVATE -Wall -Wextra)
target_compile_definitions(_core PRIVATE WALKERSIM_VERSION="${PROJECT_VERSION}")
target_link_libraries(_core PRIVATE Threads::Threads erfa sgp4)

# Into the package: src/walkersim for `make`, the wheel for `uv build`.
install(TARGETS _core LIBRARY DESTINATION walkersim)

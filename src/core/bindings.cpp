// The Python module walkersim._core: what Python can call in the C++ core.

#include <pybind11/pybind11.h>

#include "version.hpp"

PYBIND11_MODULE(_core, module) {
  module.doc() = "C++ core of walkersim";
  module.def("version", &walkersim::version, "Version of the package this core was compiled for.");
}

// The Python module walkersim._core: what Python can call in the C++ core.

#include <pybind11/pybind11.h>

#include "version.hpp"

namespace walkersim {
void register_atmosphere(pybind11::module_& module);   // bindings_atmosphere.cpp
void register_propagation(pybind11::module_& module);  // bindings_propagation.cpp
}  // namespace walkersim

PYBIND11_MODULE(_core, module) {
  module.doc() = "C++ core of walkersim";
  module.def("version", &walkersim::version, "Version of the package this core was compiled for.");
  walkersim::register_atmosphere(module);
  walkersim::register_propagation(module);
}

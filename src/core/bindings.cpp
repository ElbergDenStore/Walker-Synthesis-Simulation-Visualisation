// The Python module walkersim._core: what Python can call in the C++ core.

#include <pybind11/pybind11.h>

#include "version.hpp"

namespace walkersim {
void register_atmosphere(pybind11::module_& module);      // bindings_atmosphere.cpp
void register_propagation(pybind11::module_& module);     // bindings_propagation.cpp
void register_beams(pybind11::module_& module);           // bindings_beams.cpp
void register_link(pybind11::module_& module);            // bindings_link.cpp
void register_backhaul(pybind11::module_& module);        // bindings_backhaul.cpp
void register_simulation(pybind11::module_& module);      // bindings_simulation.cpp
void register_exact_coverage(pybind11::module_& module);  // bindings_exact_coverage.cpp
}  // namespace walkersim

PYBIND11_MODULE(_core, module) {
  module.doc() = "C++ core of walkersim";
  module.def("version", &walkersim::version, "Version of the package this core was compiled for.");
  walkersim::register_atmosphere(module);
  walkersim::register_propagation(module);
  walkersim::register_beams(module);
  walkersim::register_link(module);
  walkersim::register_backhaul(module);
  walkersim::register_simulation(module);
  walkersim::register_exact_coverage(module);
}

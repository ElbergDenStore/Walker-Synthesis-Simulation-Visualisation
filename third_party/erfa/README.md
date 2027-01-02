# ERFA, the part this project uses

[ERFA](https://github.com/liberfa/erfa) is the BSD-licensed edition of the International Astronomical Union's
SOFA library (Standards of Fundamental Astronomy). Licence: `LICENSE`.

- **Version:** ERFA 2.0.1 (SOFA release 2023-10-11), taken from the source archive of pyerfa 2.0.1.5
  (`liberfa/erfa/src`). The files are unchanged.
- **What is here:** six functions, called from `src/core/propagation`, and everything they need: `eraC2i06a`,
  `eraEra00`, `eraSp00`, `eraPom00` and `eraC2tcio` for `earth_frame.cpp`, `eraGmst82` for `sgp4_cpu.cpp`. The headers declare all of ERFA; a
  function that is not in this folder gives a linker error. To use one, copy its file and the files it calls
  from the same version.
- **Build:** `CMakeLists.txt` compiles every `.c` file here into a static library.

# SGP4

David Vallado's C++ version of SGP4, the companion code of Vallado, Crawford, Hujsak and Kelso, "Revisiting
Spacetrack Report #3" (AIAA 2006-6753). Licence: `LICENSE` (MIT).

- **Version:** "SGP4 Version 2020-07-13" (`SGP4Version` in `SGP4.h`). The file `SGP4.cpp` is Vallado's
  revision of 9 May 2023. Both files were taken from the source archive of the Python package sgp4 2.27
  (folder `extension`).
- **Unchanged:** the text is identical to Vallado's own release at
  https://github.com/CelesTrak/fundamentals-of-astrodynamics, commit
  `80c88210a111ed91197a1304e9f788ed2cb967e2` of 2024-03-29, folder `sgp4/cpp/SGP4/SGP4`. Only the
  line endings differ (LF here, CRLF there).
- **Licence:** `LICENSE` is the one in that commit. Vallado's repository changed from the MIT licence to the
  AGPL-3.0 on 2025-02-01. Do not copy a later version from there without checking that this is acceptable.
- **Use:** only `src/core/propagation/sgp4_cpu.cpp` calls it. `CMakeLists.txt` compiles it into a static
  library.

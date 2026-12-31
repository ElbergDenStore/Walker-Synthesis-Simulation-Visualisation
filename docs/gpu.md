# Coverage on a GPU

An optional part of the package counts visible satellites on a GPU, also on the one inside an Intel processor.
The counts are the same as on the processor, every one of them. Without it nothing changes: `make` builds what it
always built and needs no GPU software.

**Its speed on a real GPU has not been measured yet.** The next section is how to do that.

## On the ThinkPad

Once, for the driver and the build files (Ubuntu):

```bash
sudo apt install intel-opencl-icd ocl-icd-opencl-dev
```

Then, in the clone of this repository, on a commit that has this file:

```bash
make gpu && uv run --no-sync python -m tools.gpu_benchmark
```

It lists every device found, times the large case three times on each and on the processor, and prints a table: the
times, whether all counts are identical, and the share of cells that the device left to the processor. Expect less than
a minute after the build; in the cloud container it took 35 s. The tests are `uv run --no-sync pytest tests/test_gpu.py`.

If it finds no GPU, it says whether the driver is missing. If the driver is there: `ls -l /dev/dri` must show a
`renderD128`, and you must be allowed to open it. Over ssh that needs `sudo usermod -aG render $USER` and a new login.

`make` goes back to the build without the GPU part, and `make gpu` to the one with it.

## Using it

One argument, or one option:

```python
simulate_coverage(propagator, latitude_deg, longitude_deg, times_s, 20.0, device="gpu")
simulate(config, device="gpu")
```

```bash
walkersim simulate my_config.toml --device gpu
```

`"gpu"` is the first GPU found. `walkersim.gpu.devices()` lists all devices, and the name of one of them is accepted
too. Like the number of threads, the device is not in the configuration file: it does not change the result. A
run's `summary.json` records it next to the times. If there is no such device, the run stops and says what was found;
it never falls back to the processor unnoticed.

## What runs on the GPU, and what does not

Measured in the cloud container on 31 December 2026 (4 threads; other work ran on the same machine, so the times are
rough):

| Work | Time | On the GPU? |
|---|---|---|
| Counting for 21 460 users, 21 460 time steps, 60 satellites | 4.1 s | **yes** |
| of which positions, Kepler | 0.03 s | no: 1 % of the time |
| of which positions, SGP4 | 0.4 s | no: 10 % of the time |
| Search for the first gap, same size, limit 10 degrees, no gap found | 1.3 s | no: a user is done at the first satellite in view, and most designs fail within a few hundred time steps |
| Link simulation, 2146 users, 1441 time steps, 64 satellites | 27 s, against 0.4 s for its visibility | not yet, see below |

The first row is the shortest of three runs of `tools/gpu_benchmark.py`; the others are from when the GPU part was
written. Through OpenCL, but on the same processor (PoCL), the first case takes 6.5 s. It took 21 s when the device still
tested every satellite.

- **The device gets only satellites that somebody in the region can see**: one list for all users at each time step
  (`machinery/nearby_satellites.hpp`). For users all over the globe that leaves nothing out.
- **The processor does more than that.** It makes a list for every 32 neighbouring users. The same for the device was
  tried (`docs/performance.md`, "Attempts"): it halves the work of the device, but the processor needs time to make the
  lists. Whether that pays depends on how long a real GPU takes, which is not known.
- **A Kepler or SGP4 propagator on the GPU would save little here**, and single precision would make its positions
  worse. Positions come from any propagator on the processor, so SGP4 and backhaul work with the GPU as they are.
- **The link simulation is the next candidate.** Per user and time step it costs about 60 times as much as visibility.
  Its results are decibels, not counts, so "identical" is not available: it needs a tolerance, which is a decision.

## Why the counts are identical in single precision

The GPUs inside Intel processors of this generation have no double precision. Intel's driver source says so for this
one (`ftrSupportsFP64 = false` in `hw_info_adlp.cpp` of intel/compute-runtime), and Intel's compiler for it refuses a
kernel with `double`. Single precision places a satellite only to within about half a metre. So:

1. The device computes how far each satellite stands above the elevation limit, as a length: height above the
   horizon minus sine of the limit times slant range.
2. That length has a largest possible error. It follows from the rounding of each operation: 20 x 2^-24 x (distance of
   the satellite + distance of the user from the Earth's centre). At 1000 km height it is 16 m, or 0.0005 degrees.
   `src/core/gpu/single_precision.hpp` adds it up line by line.
3. If a satellite is closer to the limit than that, the device gives no count for that user and time step. The
   processor then counts with its own kernel, in double precision.

Satellites that the device never gets do not weaken this. The processor leaves them out, in double precision, and only
if they are below the limit of every user for certain. So it does not matter how close to the limit they are. Most are
much further away than the error bound, but not all: see the fourth point below.

What was measured:

- In the large case the processor recounts 1.1e-4 of all cells (a cell is one user at one time step;
  measured on the first 200 time steps).
- In 18 million random geometries (300 to 20 000 km), the largest error was 7 of the 20 units that the bound allows.
- With the bound set to 0, the tests fail, so they do contain cells that single precision gets wrong. They include
  users who all stand exactly at the limit, where the device leaves every cell to the processor.
- Of 59 million satellites placed at the edge of what the list may leave out (limits from -5 to 90 degrees, 200 to
  36 000 km), none that was left out was visible. The closest one was 1.8 km below a limit of 20 degrees, 110 m below one
  of 80 degrees, 4 m below one of 89 degrees and 1 cm below one of 90 degrees. The rounding of double precision is about
  a millionth of a centimetre.
- With the plane that decides who is left out 0.5 degrees too tight, five tests fail. With 0.2
  degrees they still pass.

The argument relies on the accuracy that the OpenCL standard demands of every full device (OpenCL C, "Relative Error as
ULPs"): sums and products correctly rounded, roots to 3 units in the last place. Compiler options that relax this, such
as `-cl-fast-relaxed-math`, would break it.

## Why OpenCL

The driver for Intel GPUs and the build files are in Ubuntu's own repositories, in one `apt` line. The same program
runs on AMD and NVIDIA GPUs and, with PoCL, on a plain processor, which is how it is tested without a GPU. SYCL is
closer to ordinary C++, but Ubuntu 24.04 has no package with a SYCL compiler; it takes Intel's repository and a second
compiler of its own.

## The files

| File | What it does |
|---|---|
| `src/core/gpu/visibility.cl` | the physics: what the device computes for one user and one time step |
| `src/core/gpu/single_precision.hpp` | the error bound |
| `src/core/gpu/simulate_coverage.*` | the simulation loop: positions, counts from the device, recount, sum up |
| `src/core/gpu/visibility_counter.*` | memory and queue of the device |
| `src/core/gpu/devices.*`, `opencl.hpp` | finding devices; the OpenCL headers |
| `src/core/gpu/bindings_gpu.cpp` | the Python module `walkersim._gpu`, which only `make gpu` builds |
| `src/walkersim/gpu.py` | device names |

To test without a GPU: `sudo apt install pocl-opencl-icd ocl-icd-opencl-dev`, then `make check PRESET=gpu`.

## What is not verified

- **Speed on any GPU.** Everything above ran on PoCL, which runs the kernel on the processor. That says nothing about a
  GPU.
- **Results on a real GPU.** Intel's compiler accepted the kernel for this chip (`ocloc compile -device adlp`), but it has
  not run there. The benchmark checks the counts.
- **Whether it is worth it.** The processor alone needs only 4.1 s for the large case here, and has more threads on the
  ThinkPad. With a GPU, the processor still has to compute positions, read back and add up. That took 1.7 s here (measured
  with one satellite, so that the device has little to do). So even a GPU that needs no time at all would be only about 2.4
  times faster than the processor here. Adding up on the device would be the next step then.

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

It lists every device found, times the large case on each and on the processor, checks that the counts are identical,
and prints a table. Expect a few minutes, most of it for the processor's three runs; `--time-steps 2000` takes a tenth
of that. The tests are `uv run --no-sync pytest tests/test_gpu.py`.

If it finds no GPU: `ls -l /dev/dri` must show a `renderD128`, and you must be allowed to open it. Over ssh that needs
`sudo usermod -aG render $USER` and a new login.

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

Measured in the cloud container (4 cores, shared with other work, so the times are rough). **The 31 s are out of date:** since
then the processor's coverage simulation became about 6 times faster, by leaving out satellites that a group of users cannot see
(`docs/performance.md`, "After the first round"). The large case was not timed again. The GPU loop still tests every satellite, so it
starts from further behind than this table suggests.

| Work | Time | On the GPU? |
|---|---|---|
| Counting for 21 460 users, 21 460 time steps, 60 satellites | 31 s (before the speed-up) | **yes** |
| of which positions, Kepler | 0.03 s | no: 0.1 % of the time |
| of which positions, SGP4 | 0.4 s | no: 1 % of the time |
| Search for the first gap, same size, limit 10 degrees, no gap found | 1.3 s | no: a user is done at the first satellite in view, and most designs fail within a few hundred time steps |
| Link simulation, 2146 users, 1441 time steps, 64 satellites | 27 s, against 0.4 s for its visibility | not yet, see below |

- **A Kepler or SGP4 propagator on the GPU would save nothing here**, and single precision would make its positions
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

What was measured:

- In the large case the processor recounts 1.1e-4 of all cells (a cell is one user at one time step;
  measured on the first 200 time steps).
- In 18 million random geometries (300 to 20 000 km), the largest error was 7 of the 20 units that the bound allows.
- With the bound set to 0, the tests fail, so they do contain cells that single precision gets wrong. They include
  users who all stand exactly at the limit, where the device leaves every cell to the processor.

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

- **Speed on any GPU.** Everything above ran on PoCL, which runs the kernel on the processor. It took 42 s where the
  C++ kernel then took 31 s; that says nothing about a GPU.
- **Results on a real GPU.** Intel's compiler accepts the kernel for this chip (`ocloc compile -device adlp`), but it has
  not run there. The benchmark checks the counts.
- **Whether it is worth it.** The processor's kernel is now about 6 times faster than when the GPU part was written. A GPU has to
  beat that. Giving its loop only the satellites that somebody in the region can see would help it too (`docs/performance.md`, "Ideas worth
  trying"); that is not done. The benchmark compares with the kernel as it is at that commit.
- **What the processor still does.** Positions, reading back and adding up take up to 3.5 s of the large case in the
  container (measured with one satellite, so that the device has little to do). A fast GPU will be limited by that; adding up on the device would be the next step then.

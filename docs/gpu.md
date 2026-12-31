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
times, whether all counts are identical, and the share of cells that the device left to the processor. Two more tables do the
same for the exact check ("The search for a constellation", below). Expect less than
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
| Sampled search for the first gap, same size, limit 10 degrees, no gap found | 1.3 s | no: a user is done at the first satellite in view, and most designs fail within a few hundred time steps |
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

## The search for a constellation

The exact check (`src/walkersim/exact_coverage/`) can have its points evaluated on a device. It is built, tested and measured by
`tools/gpu_benchmark.py`, but **no search uses it, because it would not be faster.** A search of one orbit height takes 1.0 s,
and 0.06 s of that is the arithmetic a device could take over (`docs/performance.md`, "What a search costs").

### The design: waves

A device is quick when it does one thing for very many points. The check of one constellation is the opposite: rounds of
some hundred to some thousand boxes, each round depending on the one before, and handing one round to a GPU takes in the order of
0.1 ms, in which the processor has done it. So the unit is a wave:

1. The processor keeps the open boxes of all open constellations.
2. The middles of all of them go to the device in one call, each with the number of its constellation.
3. The device says for each which satellite is highest.
4. The processor drops, halves and decides, by the rules of `worst_point.py`, and goes back to 2.

Steps 2 and 3 exist: `DeviceWaves.highest_satellites` in `src/walkersim/exact_coverage/device_waves.py`. For one constellation,
`find_worst_point` takes `DeviceWaves.pattern(pattern)` in place of a pattern; the logic of the proof stays where it is. That
is how it is tested, not a fast way to use it. Steps 1 and 4 for many constellations at once are not written.

### What a device can change, and what it cannot

The device computes in single precision and returns no elevation, only the number of a satellite. The processor computes the
elevation of that satellite in double precision.

**A faulty device can never create coverage or a gap, but it can lose a design.**

- **"Covered" stays proven whatever the device says.** Any satellite, also a wrong one, stands at most as high as the highest. So
  the margin computed from it is at most the true one, and a proof with margins that are too small is still a proof.
- **"Gap" is not believed without a second look.** A wrong satellite could make a gap where there is none. As for every gap,
  the search asks the simulation, which looks at all satellites in double precision.

- **A covering design can become "undecided".** Wrong satellites give margins that are too small, so the proof does not close,
  and the simulation sees no gap. A search would then report a larger constellation and count the lost ones as undecided. The
  fourth referee emulated a device that names a satellite too low at every seventh point: all 12 designs that cover at
  1000 km were undecided.

**All this is for one satellite in view.** If every place needs k satellites at once (`min_satellites_in_view`), the check asks
for the k-th highest, and the first point above no longer holds: a wrong satellite can stand higher than the k-th highest, so a
faulty device could make a gap look covered, and nothing would look at it again. So a device refuses k above 1 with an error,
and the check runs on the processor. The error bound is not the obstacle. It holds for each satellite, so a device could name the k-th
highest where its neighbours in the order are far enough away. What would make it safe is a device that names the k
highest satellites, all different, and a processor that takes the lowest of their k elevations: whichever k satellites
are named, that is at most the elevation of the k-th highest. It is not built, because no search uses a device.

A device that works as OpenCL demands changes nothing. That is what the error bound is for, it makes the results *equal*: if the second highest satellite is
closer to the highest than single precision can tell, the device says so, and the processor looks at all satellites. The bound is
17 x 2^-24 x (1 + 1 / (1 - p)) for the sine of an elevation, with p the Earth's radius over the orbit's: 1.5e-5 at 500 km.
`single_precision.hpp` adds it up. It counts on a quotient good to 2.5 units in the last place, besides what is listed under the
visible satellites above. This number is from memory of the OpenCL standard, which could not be reached from the container.

**Nothing notices a faulty device yet**, except the tests and the column `results` of the benchmark. No search uses a device,
so nothing can be lost today. A search that does needs a check of its own, in step 4: for one point in a thousand of each wave,
the processor looks at all satellites, and the search stops with an error if its sine is not the one that came with the
device's satellite. That costs a thousandth of the work without a device, and finds a fault as frequent as the referee's in the first
wave. A fault at a single point in millions would pass; it could still only lose a design.

What was measured, on PoCL:

- 250 000 random points under 100 constellations (200 to 36 000 km): every sine equals the processor's, to the last bit.
- All 1143 Deltas and 78 Stars of `data/sweeps/`, and 320 slightly smaller designs with a gap: the same verdict, margin, bounds,
  place and number of points, to the last bit.
- The device leaves 7e-5 of the points to the processor under 56 satellites, 1e-3 under 1600.
- With the bound set to 0, two of the tests fail. So they do contain points that single precision gets wrong.

### What to expect from a real GPU

| Wave (`tools/gpu_benchmark.py`) | Processor here, 4 threads | PoCL, whole | PoCL, device's part |
|---|---|---|---|
| 512 000 points, 56 satellites each | 305 ms | 316 ms | 273 ms |
| 131 072 points, 1600 satellites each | 324 ms | 552 ms | 520 ms |

(A busy machine: the same row has taken twice as long.)

- **Small constellations: little.** Of the 160 ns that the processor needs per point under 56 satellites, 80 are sines
  and cosines of the point itself. With a device the processor still does those, for the one satellite named, and places the
  points before that. So a device of any speed gains less than about 2 times on this part.
- **Large ones: a lot, probably.** Under 1600 satellites the processor needs 2500 ns per point and 80 of them stay. The rest
  is about 2 x 10^8 pairs of a point and a satellite in this wave, some 30 operations each: 6 x 10^9 in all. A GPU that
  sustains 10^12 a second needs some 10 ms for it. That is an estimate, not a measurement.
- **For a search, nothing yet.** It becomes worth it when constellations have a thousand satellites or more, so low orbits
  with a high minimum elevation. Then steps 1 and 4 above are the next thing to write. If the table shows less than 3 times for
  the large wave on the tower, do not write them.

To measure it on the ThinkPad and on the tower: the two lines under "On the ThinkPad" (on the tower with the driver of its
GPU). Read `speed-up` in the last two tables, and check that `results` says `identical`.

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
| `src/core/gpu/highest_satellite.cl` | which satellite stands highest above a point, for the exact check |
| `src/core/gpu/highest_satellite_finder.*` | hands a wave to it, and computes the elevations in double precision |
| `src/core/gpu/program.*` | compiling a kernel, and memory of the device |
| `src/core/gpu/devices.*`, `opencl.hpp` | finding devices; the OpenCL headers |
| `src/core/gpu/bindings_gpu.cpp`, `bindings_highest_satellite.cpp` | the Python module `walkersim._gpu`, which only `make gpu` builds |
| `src/walkersim/exact_coverage/device_waves.py` | the exact check's points on a device |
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

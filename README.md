# walkersim: Walker satellite constellations

This program answers two questions about satellites in low Earth orbit. How few satellites, in how many planes, cover a
region without a break? And what do users on the ground get from a given constellation: satellites in view, signal,
interference and throughput? It is a Python package around a C++ core, written for the paper *Optimal Regional LEO Walker
NTN Constellation Synthesis*, whose region is the Arctic from 55 to 84 degrees north.

| | |
|---|---|
| ![Map of the Arctic with the mean number of satellites that each user sees](docs/images/Map_Mean_Sats.png) | ![Constellation over the North Pole, with links between satellites and four ground stations](docs/images/ground_stations.png) |
| How many satellites each of 500 users sees on average, from 56 satellites at 1000 km | The same satellites, which reach four ground stations through links between them. All users are covered. |

## Install

You need Linux (macOS may work but is not tested), `git`, `make`, a C++20 compiler (GCC 11 or newer, or Clang 14) and
[uv](https://docs.astral.sh/uv/), which fetches everything else, Python included. To install uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then:

```bash
git clone https://github.com/ElbergDenStore/Walker-Synthesis-Simulation-Visualisation.git
cd Walker-Synthesis-Simulation-Visualisation
make
```

`make` lets uv create a Python environment in `.venv` with the exact versions in `uv.lock`, and compiles the C++ core. It
takes a minute or two the first time. Run it again after a change to the C++ code; Python code needs no build.

The program is called `walkersim`. Start it with `uv run walkersim ...` in the repository, or activate the environment
once per terminal (`source .venv/bin/activate`) and leave `uv run` out.

## First steps

**Simulate** a constellation of 56 satellites for six hours, and draw what its users got. The maps download the coastlines
once.

```bash
uv run walkersim simulate default_walker_delta
uv run walkersim figure run runs/default_walker_delta
```

**Look** at it in 3D. Without `--output` this opens a window in which you can turn the globe and move the time.

```bash
uv run walkersim view default_walker_delta --users covered --output runs/view.png
```

**Find** the smallest constellation for a region, here Greenland from 1000 km. This takes some seconds:

```bash
uv run walkersim synthesize numerical greenland
```

```
  Satellites  Planes x each  Kind   Phasing  Inclination  Planes apart     Margin
                                               (degrees)     (degrees)  (degrees)
          45          9 x 5  Delta        5         75.4             -     0.2113   fewest satellites
          48          8 x 6  Delta        4        76.42             -     0.8865
          49          7 x 7  Delta        2        75.35             -     0.7296
          52         4 x 13  Delta        3        78.65             -     0.6604
          57         3 x 19  Delta        0        72.49             -     0.0179*
          68         2 x 34  Delta        0      74.7015             -     0.0003*  fewest planes
  * If all its satellites flew 7 km lower, it would leave gaps.
```

The fewest satellites often fly in many planes, and each plane takes a launch of its own. So the answer is a choice: 52
satellites in 4 planes do the same as 45 in 9. Every line is proven for every place in the region and all time, with exactly
the angles printed, and so is that nothing smaller covers: the search goes through every number of planes, every phasing and
every inclination. The proof is for circular orbits of equal height with every satellite working, and the margin says how much a
design forgives: satellites 7 km lower, which is how far the Earth's own field moves a well-kept orbit, use about 0.08
degrees of it at this height. The lines marked `*` have less, and the command says which minimum elevation to ask for
instead (20.2 degrees). `--max-planes 6` sets a limit. To look at one of the lines:

```bash
uv run walkersim view runs/greenland/designs/1000km_delta_4x13.toml --users covered
```

**Ask the other way round**: you can afford 45 satellites, so how high above the horizon can they always keep one?

```bash
uv run walkersim synthesize best-elevation greenland --num-sats 45
```

```
1000 km: 20.43 degrees, with 45 satellites. Every place always has a satellite at least that high.
  Walker Delta 45/9/5: 9 planes of 5, at 75.40192 degrees.
  No constellation of those searched reaches 20.44 degrees.
```

Both sentences are proven. If fewer than 45 satellites did better, the answer would say so and also what exactly 45 do. A table
shows what fewer planes cost, and the region, the orbit heights and the limits come from the same files as above.

**Search a grid**, as the paper did, with a largest number of planes and inclinations in steps. It records why each of its
designs fails, so you can ask. This one has 52 satellites; the answer is the place and time of its worst gap, and a picture of it.

```bash
uv run walkersim synthesize grid configs/grid_search_1000km.toml
uv run walkersim synthesize explain runs/grid_search_1000km --planes 4 --sats-per-plane 13 \
    --inclination-deg 76.3 --phasing 2 --draw runs/gap.png
```

The proof holds for circular two-body orbits, a region that is a band of latitudes, and a satellite in view as the only
requirement (`src/walkersim/config/exact_search.py`). For anything else, such as SGP4 or ground stations, search a grid with
`verification = "sampled"` in the configuration. It then simulates users at chosen places and times: a gap that it
finds is real; that it finds none is evidence, not proof. `docs/certificate.md` explains the proof.
`configs/grid_search_sgp4_1000km.toml` is such a search with SGP4, the usual model of real satellites (the Earth's J2, J3 and J4; here without air drag, and below 5900 km without Sun and Moon). With `--test-with-sgp4`, the
search for the smallest constellation lays one around its proven designs by itself and sets both answers side by side:

```bash
uv run walkersim synthesize numerical greenland --test-with-sgp4 --output runs/greenland_sgp4
```

**In a browser**, for people who do not work with satellites: on the website "Optimal Walker Constellation Synthesis" one
chooses a region and asks one of two questions. How many satellites does it take? The answer is the smallest constellation that always keeps a
satellite high enough above it, and how many more satellites it takes with fewer orbital planes, which are cheaper to launch. How good can N
satellites be? The answer is how high one of them always stands. Several people can ask at once
and wait in a queue. [docs/server.md](docs/server.md) says how to run it, and what strangers can and cannot do.

```bash
uv run walkersim serve     # then open http://127.0.0.1:8000
```

[On your own machine under your own domain](docs/server.md#on-your-own-machine-under-your-own-domain) puts it on the internet.

![The first page of the website, with the latitude band in which Greenland lies](docs/images/website_start.png)

## Where the results are

| Folder | What is in it |
|---|---|
| `runs/default_walker_delta/` | a simulation: `summary.json` (the main numbers), `result.h5` (every array), `config.toml` (all settings) |
| `runs/default_walker_delta/figures/` | its maps and statistics; the `.json` beside each PNG says how it was made |
| `runs/website/` | the queue of `walkersim serve` and its results |
| `runs/greenland/` | a search: `designs.csv` has every design of the choice, `designs/` each as a configuration to simulate or view, `smallest_design.toml` the one with the fewest satellites |
| `runs/greenland_45_satellites/` | a search for the best elevation: `designs.csv` and `designs/` as above, each design with the elevation that it guarantees, `best_design.toml` the highest |
| `runs/grid_search_1000km/` | a grid search: `optimal_constellations.csv` has the smallest Walker Star of the street-of-coverage formula and the smallest design of the grid |

A run is never overwritten unless you say so. A search that was stopped continues when you give the same command again.

## Your own constellation

Copy a file from `configs/`, change it, and give its name instead of a preset:

```bash
cp configs/arctic_ground_stations.toml my_constellation.toml
uv run walkersim simulate my_constellation.toml
```

| Start from | For |
|---|---|
| `configs/arctic_ground_stations.toml` | coverage when satellites must reach a ground station, directly or through links between satellites |
| `configs/walker_star_ku_example.toml` | a Walker Star with a 12 GHz downlink |
| `configs/walker_star_ka_12h.toml`, `configs/walker_delta_fr1.toml` | downlinks at 20 and 2.2 GHz |
| `configs/smallest_with_limits.toml` | the smallest constellation with at most so many planes, or from a launch site that reaches only some inclinations |
| `configs/best_elevation.toml` | the highest elevation that so many satellites can guarantee |
| `configs/grid_search_1000km.toml` | a grid search at one orbit height |
| `configs/grid_search_sgp4_1000km.toml` | the same with SGP4 and sampled places and moments |

Names carry their units (`orbit_height_m`, `frequency_Hz`), and a number that looks like the wrong unit is refused with a
hint. The classes in `src/walkersim/config/` explain every setting. From Python:

```python
from walkersim.config import load_config
from walkersim.simulate import simulate

result = simulate(load_config("my_constellation.toml"))
print(result.summary["worst_coverage_pct"])
```

## Where to go next

| | |
|---|---|
| `uv run walkersim COMMAND --help` | the options of `simulate`, `synthesize ...`, `atmosphere`, `certify`, `figure`, `view` and `serve` |
| `uv run walkersim figure --list` | every figure and table of the paper and the report, one command each |
| [docs/server.md](docs/server.md) | the website: start it, its settings, and what it needs before it is on the internet |
| [docs/api.md](docs/api.md) | the Python functions on one page |
| [docs/certificate.md](docs/certificate.md) | the exact coverage check: what is proven, and which published designs have gaps |
| [docs/findings.md](docs/findings.md) | what was found that matters for the paper |
| [docs/regional.md](docs/regional.md) | what is possible for one region: every kind of design and what it costs, on one page |
| [data/sweeps/README.md](data/sweeps/README.md) | the smallest constellations from 500 to 1200 km |
| [STATUS.md](STATUS.md) | where the work stands |
| [docs/conventions.md](docs/conventions.md) | how the code is written; `make check` runs all tests (about a quarter of an hour) |

## Good to know

- The MATLAB toolkit that this program replaced is in the history of the repository. Its last commit is `235445d`; release
  `v1.0.0` is the version that the paper cites. `tests/reference/data/` keeps its results, and the tests compare with them.
- 3D pictures on a Linux machine without a graphics card need `sudo apt install libosmesa6 libegl1 libgl1`. The warning
  "bad X server connection" that they print there is harmless.
- Not included yet: the uplink, and a longest allowed gap instead of continuous coverage as the aim of a search.

## Licence

MIT, see [LICENSE](LICENSE). `third_party/` holds SGP4 (Vallado) and ERFA with licences of their own.

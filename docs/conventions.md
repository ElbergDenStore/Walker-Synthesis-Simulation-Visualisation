# Code conventions

The rule behind all others: someone who knows the physics, but not this code, can read a file from top to
bottom and follow it. The reasons are in `PLAN.md` ("Readable code", D12, D13, D21, D22).

## Names

- Python and C++ use `snake_case` for functions and variables, `PascalCase` for classes and structs, and
  `UPPER_CASE` for constants.
- Put the unit in the name wherever it could be mistaken: `orbit_height_m`, `min_elevation_deg`,
  `target_PFD_dBW_m2_MHz`.
- Quantities in the code and in configuration files are in SI units (angles in degrees): `orbit_height_m`,
  `frequency_Hz`. What a person reads or types may be in kilometres, and then says `_km`: a list or table of
  altitudes (`orbit_heights_km` of a search, the column `orbit_height_km` of a sweep), a file name, a plot
  axis, and a command-line option with the figure function that receives it.
- Units and acronyms keep their capitals: `PFD`, `SINR`, `dBm`, `dBW`, `MHz`, `Gbps`.
- Write words out: `config`, never `cfg`; `num_planes`, not `np`. The allowed short forms are `ue`, `sat`,
  `PFD`, `SINR` and `ecef`.
- There is one Earth: users stand on the WGS84 ellipsoid, and a closed formula that needs a sphere takes the
  equatorial radius, from which orbit heights are measured (`EARTH_RADIUS_EQUATOR_m`).

- One thing has one name everywhere:

| Name | Meaning |
|---|---|
| `num_sats` | satellites in a whole constellation |
| `latitude_range_deg`, `longitude_range_deg` | bounds of a region, `(south, north)` and `(west, east)` |
| `min_latitude_deg`, `min_elevation_deg` | lowest latitude to cover, lowest elevation that serves; in this order as arguments |
| `backhaul` | how satellites reach the ground network: ground stations and, optionally, inter-satellite links |
| `rx_antenna` | the user's antenna: `flat_array` or `dish` |
| `earth_frame` | the inertial axes in which orbits are given, and how the Earth turns in them |
| `NO_SATELLITE`, `NO_BEAM` | -1 in an array of satellite or beam numbers |

## Files and functions

- A file does one thing and stays under about 300 lines. A function stays under about 50.
- Every file, and every public function, has a docstring (in C++, a comment above it).
- The docstring of a formula names its source: the paper's equation, SMAD, the ITU-R recommendation or the
  3GPP report.
- Keep path handling, argument parsing and file searching in helper functions, so that the technical code is
  what the reader sees.
- Do not write elaborate protection code. If the input is wrong, let it fail with a clear error.

## Comments

- A comment says what the next block is for, or why it is done that way.
- No numbered comments, no banners, no notes about past fixes, no commented-out code.

## Data

- Double precision everywhere (D8). The one exception, on a GPU, decides nothing that single precision could get wrong
  (`docs/gpu.md`).
- Results are arrays indexed `[ue, time]`; positions are `[time, satellite, xyz]`. State the shape in the
  docstring.
- Configuration is typed and loaded from TOML (D13). Presets are package data in `src/walkersim/presets/`;
  `configs/` holds examples for users.
- A physical setting has its plausible range beside it: `Annotated[float, Between("30 MHz", "300 GHz")]`
  (`config/plausible.py`). The range is there to catch a wrong unit, so make it wide.
- An angle of a design, or an edge of its region, is never rounded by the code that writes it (D55). Text states the stored
  value (`walkersim.angle_text`). Only the title of a picture may have two decimals (`angle_in_title`), if the JSON file beside it holds
  the design in full. A table gets the design from `as_printed` (`plotting/stated_design.py`), which rounds only
  as far as the design is still proven to cover.
- Every random draw takes a seed, and the seed is saved with the result (D11).

## Python

- Python 3.11 or newer, with type hints.
- `ruff` checks and formats the code.

A typical function:

```python
def free_space_path_loss_dB(distance_m: np.ndarray, frequency_Hz: float) -> np.ndarray:
    """Return the free-space path loss, 20 log10(4 pi d f / c) (ITU-R P.525).

    `distance_m` and the result are `[ue, time]`.
    """
    wavelength_m = SPEED_OF_LIGHT_m_s / frequency_Hz
    return 20 * np.log10(4 * np.pi * distance_m / wavelength_m)
```

## C++

- C++20, namespace `walkersim`. `clang-format` formats the code.
- Use plain functions and structs, `std::span` and `std::vector`.
- No template metaprogramming, no macros, and no inheritance except the propagator interface.
- `physics/` holds formulas on plain data. Threads, batching, memory management and hardware never appear
  there; they live in `machinery/`. `make lint` checks this (D12).
- `gpu/` is the optional module `walkersim._gpu`; nothing outside it uses OpenCL. What a device computes is in a `.cl`
  file of its own, with the formula of its C++ twin in `physics/`. If the visibility rule changes, change both
  (`docs/gpu.md`).
- Only the files called `bindings...` know about Python.
  `bindings_numpy.hpp` holds what they share: how a NumPy array becomes a `std::span` for a kernel.
- A constant that both languages need is written in `constants.hpp` and in `constants.py`, under the same name.
  `tests/test_constants.py` checks that the values agree.
- Do not change anything in `third_party/`.

## Two versions of every kernel

Each C++ kernel has a NumPy twin in `src/walkersim/reference/` (D4). The twin is written to be read, not to be
fast: it states the formula the way the paper or its source does. It is tested against MATLAB's results, and the
kernel is tested against the twin. Where MATLAB was wrong, the test computes MATLAB's inputs itself
(`tests/reference/matlab_link.py`) and hands them to the same functions (D35).

## Layers

The Python package is a stack. A module imports only from lines above its own, so a lower one can be read and changed
without the higher ones. `tests/test_layers.py` reads this table and fails if an import goes the other way, or if a
new module is missing here.

| Layer | What it is about |
|---|---|
| `constants`, `numerics`, `angle_text`, `processors`, `provenance`, `gpu`, `geodesy` | numbers and the machine; `_core` and `_gpu`, the C++ modules, are below everything |
| `geometry`, `users` | closed formulas; places on the ground |
| `config` | what a person chooses |
| `coverage`, `propagation`, `backhaul` | which satellites are where, and who sees them |
| `orbit_history` | what real constellations have done, measured from published orbits over time |
| `link` | the downlink |
| `reference` | the readable twins of the C++ kernels |
| `results` | what a simulation returns, and its folder |
| `simulate` | one simulation, put together from the layers above |
| `exact_coverage` | the proof that a constellation covers a band of latitudes at all times, or one region from a ground track that repeats, on circles or ellipses |
| `synthesis` | the search for the smallest constellation: `synthesis/smallest/` is the main one, over every design; beside it the grid search of the paper, `synthesis/regional/` for one region on a repeating track, and `synthesis/regional_ellipses/` for one on orbits that linger over it |
| `certification` | experiments with its designs and with the ways to test them |
| `plotting` | figures and the 3D view |
| `simulate_command`, `cli` | the command line |
| `web` | the website: the command line with a queue in front |

In C++, `physics/` and `propagation/` hold what a kernel computes, `machinery/` how it is made fast, and the files
directly in `src/core/` (`simulate`, `first_gap`, `beam_signals`, `simulate_link`) put the two together. `physics/` never
includes `machinery/`.

## Adding a propagator backend

A propagator turns orbits and times into Earth-fixed positions. The simulator, the search and the viewer all
get theirs from `walkersim.propagation.create_propagator`, by name. It gives positions only: the axes of a satellite, to
which its beams are fixed, need the direction of flight, and `velocities_ecef` (`src/core/propagation/velocity.hpp`)
derives that from positions half a second apart.

1. `src/core/propagation/<name>.hpp` and `.cpp`: the class, derived from `Propagator` (`propagator.hpp` says what it must
   promise). The build finds the files by itself. A library goes into `CMakeLists.txt`.
2. `src/core/bindings_propagation.cpp`: the `#include`, and one `py::class_<NewClass, Propagator>` block with its
   constructor. `positions_ecef` and `num_sats` are inherited.
3. `src/walkersim/propagation.py`: the class in the import from `walkersim._core`, a function
   `(orbits, epoch, earth_frame) -> Propagator` that creates it, and its line in `PROPAGATORS`.
4. `src/walkersim/config/simulation.py`: the name in `PropagatorName`, which is what a configuration file may say.
5. `src/walkersim/reference/<name>.py`: the NumPy twin, if the formulas are ours. For a library, such as SGP4, compare
   with published positions instead.
6. `tests/test_<name>.py`: its accuracy, against the twin or those positions (`tests/test_propagation.py` for Kepler,
   `tests/test_sgp4.py`). The promises of the interface, and that the registry and the configuration know the same names,
   are checked for every name in `PROPAGATORS` without a new test.

`earth_frame` is a name in `EARTH_FRAMES`. `earth_frame_at(epoch, earth_frame)` returns what the C++ class takes, an
`EarthFrame` (`earth_frame.hpp`): either an angle at the epoch and a rate, which is all a backend needs for
`equator_of_date`, or `Iau2006`. A backend that cannot use one of them raises a ValueError.

## Adding a user distribution

A distribution places users in a region. `DISTRIBUTIONS` (`src/walkersim/users/distributions.py`) says everything the rest
of the package and its documents need to know about it: the function, the settings it takes, and its name in the title of
a figure.

1. `src/walkersim/users/<name>.py`: a function `(latitude_range_deg, longitude_range_deg, ...) -> Users`. Its other
   arguments are named like the fields of `UserConfig` they come from. Its docstring says where it puts users: the
   configuration and `docs/api.md` refer to it.
2. `src/walkersim/users/distributions.py`: the import and one line in `DISTRIBUTIONS`. If `seed` is among the settings, the
   seed is written into run folders and figures.
3. `tests/users/test_<name>.py`: what makes this distribution what it is. That every distribution can be named in a
   configuration, stays in the region and leaves excluded boxes empty is tested for all in
   `tests/users/test_distributions.py`.

A distribution with a setting that no other has needs two more steps: a field in `UserConfig`
(`src/walkersim/config/simulation.py`), None unless given, which is then refused for the kinds that do not use it; and a
value for the tests, in `SETTINGS` in `tests/users/test_distributions.py`.

## Simulating another frequency band

A band is not a preset of its own: a configuration file says everything about a run, so that a run folder explains itself.

1. Copy the example nearest to the band: `src/walkersim/presets/default_walker_star.toml` (12 GHz),
   `configs/walker_star_ka_12h.toml` (20 GHz) or `configs/walker_delta_fr1.toml` (2.2 GHz).
2. In `[link]`, change `frequency_Hz`, `bandwidth_Hz`, `target_PFD_dBW_m2_MHz`, `rx_gain_dBi` and `noise_figure_dB`. The
   gain of the satellite follows from the frequency, unless `tx_gain_dBi` is given.
3. The atmosphere: with `use_P618 = false`, set `fixed_atmospheric_loss_dB` for the band. `use_P618 = true` needs a table for
   the frequency. The repository has 13.5 and 20 GHz (`data/p618/`), not the 12 GHz of the presets; for any other frequency the
   simulation stops before it starts and lists the tables there are. `walkersim atmosphere CONFIG --output FILE`
   makes one for a configuration; name its file in `P618_table_file`, or put it in `data/p618/`, where it
   is found by its frequency.

To give the file to others:

4. As an example, put it in `configs/`; as a preset, which a user can name on the command line, in
   `src/walkersim/presets/`. The tests find it there and check that it loads.

## Adding a question to the first page of the website

The page has one form for its two main questions, "How many satellites does it take?" and "How good can N satellites be?" (`question` in
`Answers`). They share every field except the one that each looks for. What belongs to one of them only has the class `if-satellites` or
`if-elevation` in `start.html`, and its field is set to its default for the other in `read_answers`. A new field for both needs none of that.

The questions and the text under "Advanced" say the same search, so a question is translated both ways. An example is
`min_elevation_deg`. To offer another answer to a question that exists, such as another height, add it to its list in
`choices.py`; nothing else is needed.

1. `src/walkersim/web/form.py`: a field in `Answers`. Its default is what the page opens with.
2. `src/walkersim/web/choices.py`: what is allowed. A number gets a line in `NUMBERS`; a list to choose from is a list of its
   own there, with a line in `CHOICES`.
3. `src/walkersim/web/form.py`: `_configuration_from` puts the answer into the configuration, and `answers_from` reads it back.
4. `src/walkersim/web/templates/start.html`: the field, with the macro `number` or a loop over the list. A list has to be
   handed to the template in `_start_page` (`start_page.py`).

The scripts take every field with one value from the form, so they need no change. A question with several answers, as `places`
is, needs more: `read_form` (`page_setup.py`) puts the values of a field that comes several times on lines of one text, which `form.py`
reads; a hidden field of the same name and no value says that nothing was chosen, because a browser sends nothing for an empty
list; and `showAnswers` in `static/start.js` fills it in. If the answer is not in the configuration, as the names of the places are
not, it also goes into `JobRequest`, or a job that is changed later has lost it. `tests/web/test_form.py` fails if a step is missing for the
default; add another value of the new answer to `test_every_place_view_and_height_makes_an_accepted_search_and_comes_back`.

## Adding a word of the field to the website

The pages use the words of the field, and "Orbital mechanics 101" explains each of them. `orbital plane` is an example.

1. `src/walkersim/plotting/plain_words.py`: the word, in `Terms`. Pages write `{{ t.orbital_plane }}`, Python `TERMS.orbital_plane`,
   never the word itself, so that it can be changed in one line.
2. `src/walkersim/web/orbital_mechanics.py`: the word in the `terms` of an entry, or a new `Entry` with two or three sentences. Its place
   is after the entries that it builds on. A drawing is a macro in `templates/drawings.html`.

The links come by themselves (`term_links.py`). Do not explain the word on the page as well. `tests/web/test_orbital_mechanics.py` fails if a word
of `Terms` has no entry, and is the place to calculate a number that an entry states. `tests/web/test_pages.py` fails if a page uses a word of the
field that leads nowhere.

## Adding a kind of job to the website

A job is one or more commands of `walkersim`, so the command comes first and is tested without the website (D56). An example is
`nearest_miss`; `best_elevation` is one that is asked for with the form and can take minutes.

1. `src/walkersim/web/job_types.py`: its name in `JobKind`, and a field in `JobRequest` if it needs more than a configuration.
2. `src/walkersim/web/job_commands.py`: a function that returns its commands, and a line in `COMMANDS_OF_KIND`. A command that can
   take minutes should have the option `--max-minutes`, write what it has found as it goes, and say `takes_minutes`: then a job that
   runs out of time still has a result. Pictures for
   everybody go to the folder `pictures/`, drawn with `--plain`. `files_to_write` says where the configuration goes, and
   `FOLDERS_OF_RESULTS` in `job_folder.py` which folders can be downloaded.
3. `src/walkersim/web/templates/<name>.html`: the page of the result. Begin with a copy of `nearest_miss.html`. A new picture
   needs its title and caption in `CAPTIONS` in `job_folder.py`; without them it is not shown.
4. `src/walkersim/web/results.py`: a function that reads what the page shows, and a line in `RESULTS`. `job_pages.py`: a route
   for the button that asks for the job.
5. `src/walkersim/web/service.py`: `ask_...`, which checks the request and queues it; the route in `job_pages.py` and one in
   `api.py`, for scripts, call it.
6. `src/walkersim/web/titles.py`: what the job is called in lists, in `title_of`.

A new kind of search also needs its estimate in `search_cost.py`, measured, and what it says while it runs: a file of words such as
`elevation_words.py`, named in `words_of` in `results.py`, and its part of `templates/job.html`. The file with the design that its page shows goes into `DESIGN_OF_SEARCH`
in `job_commands.py`; then "Look at it", the engineers' figures and "more planes" work for it.

`tests/web/test_pages.py` fails if steps 2 to 4 are missing. Waiting, stopping, limits, downloads and the queue are the same for every kind.

## Tests

- `tests/` mirrors `src/walkersim/`. Tests against MATLAB's results are in `tests/reference/`.
- Load the reference files through the `matlab_reference` fixture (`tests/reference/conftest.py`). It
  gives plain Python objects; `docs/reference_data.md` describes every variable.
- Tolerances come from the table in `PLAN.md`, "How the port is checked".
- If a reference file is missing, the test is skipped with a message that names the file.
- A test's name says what must hold: `test_a_claimed_task_cannot_be_claimed_again`.

## Figures

Every figure is saved through one save function. The style rules are D20 in `PLAN.md`.

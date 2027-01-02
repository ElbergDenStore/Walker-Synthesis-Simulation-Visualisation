# Making figures

Every figure has the same look and is written by one function. The look is set in
`src/walkersim/plotting/style.py`, the saving in `src/walkersim/plotting/save.py`. The decision is D20 in
`PLAN.md`.

## Rules

- **Format:** PNG only, 300 dpi, 6 x 4 in, which is 1800 x 1200 pixels. For another size, pass `figsize` to
  `plt.subplots`.
- **Font:** the first one installed from `SERIF_FONTS` in `style.py`. Times New Roman comes first, then free
  fonts with the same letter widths. The last one comes with Matplotlib.
- **Labels:** important words are capitalised and the unit is in parentheses: "Orbit Height (km)". This also
  holds for colour bars. Only counts and ratios have no unit.
- **Values as colour:** `viridis`, low is blue and high is yellow.
- **Separate series:** `SERIES_COLORS`, in that order. With more than four, use markers or line styles too.
- **Title:** the figure must be understood on its own. Name every parameter that changes the result, for
  example a beam utilisation of 20 %. Leave out a parameter that changes nothing.
- **Saving:** only through `save_figure`. A test fails if `savefig` or `imsave` is used elsewhere in
  `src/walkersim`.

## Example

```python
from matplotlib import pyplot as plt
from walkersim.plotting.save import save_figure
from walkersim.plotting.style import apply_style, axis_label, figure_title

apply_style()
figure, axes = plt.subplots()
axes.plot([500, 800, 1200], [168, 85, 52], "o")
axes.set(xlabel=axis_label("orbit height", "km"), ylabel=axis_label("satellite count", None))
axes.set_title(figure_title("optimal walker star", {"min. elevation": "20°", "latitude": "54.6°"}))
save_figure(figure, "runs/example/star.png", command="python example.py", config={"min_elevation_deg": 20})
```

For values shown as colour, add `add_colorbar(points, axes, "path loss", "dB")`, where `points` is what the
plotting call returned. `src/walkersim/plotting/sample.py` is a complete figure that uses every part.

## The 3D viewer

`src/walkersim/plotting/viewer.py` shows a constellation on a globe: in a window, or as a PNG without a display.
It takes a preset or a simulation configuration file.

```bash
walkersim view default_walker_delta                                          # window with a time slider
walkersim view default_walker_star --pole --directions --output runs/star.png
walkersim view my.toml --users covered --time-s 124 \
    --camera 56 0 --distance-km 7200 --map 50m --output runs/gap.png             # close view of a coverage gap
```

`--plain` writes the title and the legend for people who do not work with satellites, as the website shows them.
With `--min-satellites-in-view 2`, `--users covered` colours who has at least two satellites in view, and the legend says so.

In Python, `view_constellation` and `render_constellation` do the same, with `ViewOptions` for what is shown and
`Camera` for the place it is seen from. `--help` lists the options.

- **Size:** 1800 x 1200 like every other figure. The globe leaves room at the sides for the legend and the
  colour bar, so a square image is not needed.
- **Camera:** straight above a place, given as latitude, longitude and distance from the Earth's centre, with
  north up. Without arguments it is above the middle of the region of interest and shows the orbits in full.
  `--pole` looks down on the North Pole; with `--directions` it shows the seam of a Walker Star. MATLAB's view is
  `--camera 57 -9`. MATLAB meant to be 14 756 km above the ground but was 12 758 km, because
  `show_constellation.m` adds 1000 m where it means 1000 km. Its field of view was wider.
- **Orbits** are drawn as the circles they are in inertial axes, over the Earth as it is turned at the instant
  shown. Their tracks over the turning Earth would not close, and would hide the shape of the constellation.
- **Frame:** at one instant the image is the same in both. `earth_fixed`, the default, keeps the globe still when
  the slider moves, so the region stays in view. `inertial` keeps the orbital planes still and turns the globe.
- **Many orbits:** of more than 24 orbital planes, 24 orbits are drawn, evenly spread, because hundreds of lines hide the Earth and the
  footprints. The legend says so ("Orbit (24 of 241)"), and so does `num_orbits_drawn` in the sidecar. All satellites are drawn.
- **Legend:** it lists what can be seen in this picture: in a close view, the orbits and satellites are often outside of it. The globe moves to
  the right as far as the legend needs, if it is seen in full.
- **Footprints** end where the satellite is at the minimum elevation above the WGS84 horizon, as in the coverage
  simulation. A user inside a line is covered, also in a close view.
- **User colours** (`visible_count`) use one scale for all instants of a simulation, so images can be compared.
- **Map:** Natural Earth at 1:110 million is part of the package. `--map 50m` and `10m`, for close views, are
  downloaded at first use.
- Without a graphics card, Linux needs `libosmesa6 libegl1 libgl1`. VTK then prints "bad X server connection" and
  goes on; that is harmless.

## The figures of the paper and the report

```
walkersim figure --list
walkersim figure orbit-altitude --output figures
walkersim figure orbit-altitude --help
```

Tables are made by the same command and written as `.tex`; the lines above the table say how it was made. The
default folder is `figures/`. The files have the names the paper or the report uses.

To add a figure:

1. Write a module in `src/walkersim/plotting/figures/`: one function that computes the numbers, one that draws
   them, and `make(output_dir, **options)`, which saves the figure and returns the paths it wrote. Get the
   `command` for `save_figure` from `figure_command`, and use `write_table` for a table.
2. If the figure has its own options, add `add_arguments(parser)` to the module. Their names must be the
   arguments of `make`.
3. Add one line to `FIGURES` in `src/walkersim/plotting/figures/__init__.py`. Name a figure of the report by its
   LaTeX label.
4. Add its name and file to `AVAILABLE_FIGURES` in `tests/plotting/figures/test_command.py`, and a test of its numbers.

One module can make several figures; its options then belong to all of them. `delta_vs_star.py` is an example.
If a number comes from a stored result and not from this code, say so in `notes`.

A table or title that states a design gets it from `as_printed` (`src/walkersim/plotting/stated_design.py`) and
hands it to `write_table(designs=...)`. No figure rounds an inclination itself: a rounded design can have a gap that
the stored one has not, and `tests/plotting/figures/test_stated_designs.py` reads every table back and checks.

The figures `real-storm`, `real-places`, `real-planes`, `real-zonal` and `repeating-tracks` belong to `docs/real_constellations.md`. They are drawn from the tables in
`data/real_constellations/` and kept there, in `figures/`. `regional-designs` and `regional-outlines` belong to `docs/regional_designs.md` in the same way, with
`data/regional_designs/`, and `irregular-place` and `irregular-denmark` to `docs/regional_beyond_walker.md`, with `data/beyond_walker/`. `real-24-hours`, `real-ellipses`, `real-bands`, `real-low-tracks`, `real-one-track`, `real-track-places`, `real-followers`, `real-oneweb` and `real-sun` belong to
`docs/real_regional_constellations.md`, with `data/real_regional/`. `ellipses-against-walker`, `ellipses-by-width`, `ellipse-24h`, `ellipse-16h`, `ellipse-12h`, `held-ellipse-24h`, `circle-24h` and
`circle-12h` belong to `docs/regional_ellipses.md`, with `data/regional_ellipses/`. The last six take `--region` and `--min-elevation-deg`, for the map of
any constellation in the table. `regional-overview` belongs to `docs/regional.md`, which sums these studies up, and is kept in `data/regional_overview/figures/`.

## The figures of a simulation run

```bash
walkersim simulate my.toml --output runs/my_run
walkersim figure run runs/my_run                                  # everything, into runs/my_run/figures/
walkersim figure run runs/my_run --only Map_Mean_Sats --output figures
walkersim figure run runs/my_run --plain --output pictures        # the maps for everybody
walkersim figure run runs/population --compare runs/uniform       # the CDFs of two runs in one plot
```

| Name | Shows | Needs |
|---|---|---|
| `Map_UE_Distribution` | where the users are | |
| `Map_Mean_Sats`, `Map_Min_Sats` | mean and smallest number of satellites in view, per user | |
| `Map_Coverage_Prob` | share of the time with a satellite, per user | |
| `Map_Mean_Throughput` | mean throughput, per user | link |
| `Elevation_distribution` | elevation of the serving satellite, over all users and times | service history |
| `nadir_steering_distribution` | angle by which the satellite steers its beam | service history |
| `Global_Stats` | throughput density and CDF, with a table of settings and results | link |
| `Throughput_CDF`, `SINR_CDF` | the distributions on their own | link |

The names are MATLAB's, except for the last row, which is new. A figure that the run has no data for is skipped,
and the command says why. A run with a link always has a service history; one without needs `--store-service`.

- **Maps** show each user as a point; nothing is interpolated between them. With fewer than 100 users the value is
  written on the point. The projection follows the region: conic at high latitudes, polar if the region goes at
  least half way around the pole, Equal Earth otherwise.
- **Coverage probability** has classes that get narrower towards 100 %, with one for exactly 100 %. They are the
  same for every run.
- **`--plain`** draws only the maps of the mean number of satellites and of the throughput, with titles that everybody
  understands (`src/walkersim/plotting/plain_words.py`). The first of them then has classes in place of an even scale: a
  place with fewer than one satellite on average, which has none at times, is orange, and everything above ten looks much
  the same.
- **`--min-satellites-in-view K`** is for a design that has to keep K satellites in view of every place. A simulation only
  counts them, so its configuration does not say K. The maps in plain words and of the minimum then show fewer than K in
  orange, and the map of the coverage probability shows the share of the time with at least K. That one needs a run with a service history.
- **`--compare`** draws only the two CDFs and adds `_Comparison` to their names. The legend has the names of the run
  folders and the settings that differ; the title has those that all runs share.

The figures are listed in `run_figures.py` and drawn in `run_maps.py` and `run_statistics.py`, all in
`src/walkersim/plotting/figures/`.

## The figure of a search

`walkersim figure search runs/my_search` draws the smallest constellation at each orbit height of any search
(`Smallest_Constellations.png`, in the search's folder `figures/`), with the smallest Walker Star of the formula
beside it where the formula applies. It needs designs at two orbit heights or more. `--compare runs/other_search` draws a second
search of the same region in place of the formula, for example the Walker Star beside the Delta, and `--plain` uses words that
everybody understands.
`walkersim synthesize designs runs/my_search` writes the same designs as a table, and each as a configuration that
`walkersim simulate` and `walkersim view` take. With several searches, `--smallest FILE` also writes the smallest design of all.
A constellation serves a strip south of the equator exactly as the same strip north of it, so `--side south` or `--side both` puts
the users of these simulations there:

```bash
walkersim figure search runs/delta --compare runs/star --plain --output pictures
walkersim synthesize designs runs/delta runs/star --smallest smallest.toml
walkersim synthesize nearest-miss runs/delta runs/star --orbit-height-km 1000 --fewer-than 46 --output miss
walkersim synthesize nearest-miss runs/greenland --orbit-height-km 1000 --fewer-than 45 --output miss
```

The last two answer "why not fewer?": of the designs with fewer satellites than `--fewer-than`, they find the one whose worst
moment is the least bad. After grid searches these are the designs of the grids; after `walkersim synthesize numerical`, every
design. That search writes its table, `designs.csv`, and the configurations by itself, and takes `--side` too. `--output` writes `nearest_miss.json`, with the place, the time and how low the highest satellite
stood (the k-th highest, if the searches want k in view), and `Gap.png`, that moment seen from above (`--plain` for everybody's words). `walkersim synthesize explain` says the
same of a design that you name.

## The moving pictures of the website

"Orbital mechanics 101" on the website shows four loops and a drawing. They are files of the package, in
`src/walkersim/web/static/loops/`, and are made by commands like every figure. The website draws nothing itself.

```bash
for name in earth-turns geostationary planes-drift north-lower apogee-stays; do
    walkersim figure $name --output src/walkersim/web/static/loops
done
```

| Name | Shows | One loop | Files |
|---|---|---|---|
| `earth-turns` | the Earth turning under one low orbit, and the band of latitudes that the satellite passes over | 12 s: 15 turns of the satellite, 23.6 hours, 7100 times as fast | `.avif`, 0.45 MB; still: `.jpg` |
| `geostationary` | how low a geostationary satellite stands in the north, to scale | a still picture | `.svg`, 1 kB |
| `planes-drift` | two equal orbital planes that turn together, and two of different inclination that drift apart | 10 s: 46 days, 6 days a second | `.svg`, 17 kB; still: `.svg` |
| `north-lower` | a circular orbit that slides south and back, lower in the north, and a frozen orbit that stays halfway; the shift drawn 50 times too large | 12 s: 181 days, half a month a second | `.svg`, 12 kB; still: `.svg` |
| `apogee-stays` | the apogee of an ellipse at 45 degrees, which wanders, and at 63.4 degrees, where it stays | 12 s: 4 years, 4 months a second | `.svg`, 9 kB; still: `.svg` |

- **Numbers:** the rates come from `walkersim.geometry.orbit_drift`, the satellite of `earth-turns` from SGP4. The `.json`
  beside each loop holds the command and the numbers it shows. A test fails when a formula and a stored file no longer agree;
  then run the command again.
- **What is left out:** `apogee-stays` shows the Earth's flattening alone. The Moon and the Sun also move such high orbits,
  and real satellites correct for them. `planes-drift` leaves out J3 and J4, which are some 400 to 700 times smaller
  than J2. `north-lower` shows J3 alone with the turning by J2. The terms after it (J4 to J9) change its 7.2 km at 75 degrees to
  6.7 km, those of a polar orbit from 7.5 to 9 km, and between about 60 and 68 degrees most of the shift: that is from an
  integration of the orbit that is not part of the package. The dip and rise by J2 within each orbit, 1.4 km, is not drawn.
- **Format:** the drawings are SVG that moves by itself (`<animate>`): a few kilobytes, sharp at every size, no
  script. The globe needs frames. Its 240 frames of 800 x 600 pixels have 6.4 MB as animated WebP and 0.45 MB as AVIF, which
  every browser since 2023 plays; an older one shows the still picture.
- **Colours:** all are drawn on dark sky, so one file serves light and dark pages.
- **Standing still:** a page names the still picture for people who asked for less motion, and for pages without scripts:

```html
<picture>
  <source media="(prefers-reduced-motion: reduce), (scripting: none)" srcset="/static/loops/earth-turns-still.jpg">
  <source type="image/avif" srcset="/static/loops/earth-turns.avif">
  <img src="/static/loops/earth-turns-still.jpg" width="800" height="600" loading="lazy" alt="...">
</picture>
```

Their captions, and what is read to those who cannot see them, are in `src/walkersim/web/moving_pictures.py`.

`walkersim figure earth-turns --frames-per-turn 2` makes a coarse loop in seconds, to try a change. The common parts are in
`loop_parts.py`, the globe is drawn in `globe_frames.py`, both in `src/walkersim/plotting/figures/`.

## The pictures in the README

`docs/images/` holds them at two thirds of their size and in 256 colours, to keep the repository small. To make them again:

```bash
walkersim simulate default_walker_delta
walkersim figure run runs/default_walker_delta --only Map_Mean_Sats --output runs/images
walkersim view configs/arctic_ground_stations.toml --pole --users covered --output runs/images/ground_stations.png
python -c "
from pathlib import Path
from PIL import Image
for path in Path('runs/images').glob('*.png'):
    Image.open(path).convert('RGB').resize((1200, 800)).quantize(256).save(Path('docs/images') / path.name)
"
```

## The sidecar

`save_figure` writes `star.json` next to `star.png`:

| Field | Content |
|---|---|
| `command` | the command that makes the figure again |
| `config` | every setting used, from a dictionary or a dataclass |
| `seed` | the random seed, or `null` when nothing was random |
| `notes` | free text, or `null` |
| `git` | `commit`, and `dirty`: whether there were uncommitted changes, new files included |
| `versions` | Python, walkersim, NumPy, SciPy and Matplotlib |
| `created_utc` | when the figure was saved |

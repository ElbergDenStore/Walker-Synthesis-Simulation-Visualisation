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

## The figures of the paper

```
walkersim figure --list
walkersim figure orbit-altitude --output figures
walkersim figure orbit-altitude --help
```

Tables are made by the same command and written as `.tex`; the lines above the table say how it was made. The
default folder is `figures/`. The files have the names the paper uses.

To add a figure:

1. Write a module in `src/walkersim/plotting/figures/`: one function that computes the numbers, one that draws
   them, and `make(output_dir, **options)`, which saves the figure and returns the paths it wrote. Get the
   `command` for `save_figure` from `figure_command`, and use `write_table` for a table.
2. If the figure has its own options, add `add_arguments(parser)` to the module. Their names must be the
   arguments of `make`.
3. Add one line to `FIGURES` in `src/walkersim/plotting/figures/__init__.py`. A figure whose data does not exist
   yet gets `waits_for` instead of a module, so that the list stays complete.

One module can make several figures; its options then belong to all of them. `delta_vs_star.py` is an example.
If a number comes from a stored result and not from this code, say so in `notes`.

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

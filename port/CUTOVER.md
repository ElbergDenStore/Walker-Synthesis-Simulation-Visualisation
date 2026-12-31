# Taking MATLAB out of the repository

The last task of the port (issue 25, decisions D30 and D31). The tests no longer read anything of what goes, so this is
a deletion plus the sentences that would otherwise be wrong. It was rehearsed once in a fresh clone, as written here.
This file goes too: open it somewhere else before you start.

## Before

- No other branch that is still to be merged may touch the files under "Delete".
- **Merge the pull request into `dev` with a merge commit, not squashed.** The reference data names commit `6195ee4`,
  which only the port branch has. `235445d`, `5ac575c` and the release `v1.0.0`, which the paper cites, are on `dev` already.
- On the ThinkPad, move the WorldPop raster out of the clone's `functions/data/` first. Git does not track it, so the
  deletion leaves it alone, but a later `git clean` would not. Then set `WALKERSIM_WORLDPOP_TIF` to its new place.

## Delete

From the root of the repository, with nothing uncommitted:

```bash
git rm -r -q functions plotting_scripts validators port copilot_instructions.md ':(glob)*.m' ':(glob)*.mat'
git rm -q tools/convert_matlab_reference.py tools/convert_matlab_data.py tests/reference/test_matlab_originals.py
```

| Goes | |
|---|---|
| `functions/`, `plotting_scripts/`, `validators/` | the MATLAB code, its maps and its old outputs |
| nine `.m` files and `optimal_constellations.mat` at the top level | the MATLAB programs and their last result |
| `port/` | the export script, its `.mat` files, the kick-off prompt, this file |
| `copilot_instructions.md` | the style rules for the MATLAB code; `docs/conventions.md` and `docs/plotting.md` replaced them |
| the two converters and their test | they compare with files that are gone |

| Stays at the top level | |
|---|---|
| `src/`, `third_party/`, `tests/`, `tools/`, `configs/`, `data/`, `docs/` | the package; MATLAB's results are in `tests/reference/data/` |
| `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, `PLAN.md` | |
| `pyproject.toml`, `uv.lock`, `CMakeLists.txt`, `CMakePresets.json`, `Makefile`, `.python-version`, `.clang-format` | |
| `.github/`, `.claude/`, `.gitignore`, `.gitattributes` | |

## Change

The commit to name is **`235445d`**: the author's last commit to the toolkit. No MATLAB file changed after it, it is on
`dev`, and `git show 235445d:<path>` prints any file.

```bash
# Comments that name a deleted script. The code they describe does not change.
sed -i 's/(equation (10) of the paper, synthesis_preset\.m)/(equation (10) of the paper)/' src/walkersim/config/synthesis.py
sed -i 's/, as in plot_sweep_delta\.m\././' src/walkersim/synthesis/sweep_files.py
sed -i 's/are in the order of gridsearch\.m: by/are ordered by/' src/walkersim/synthesis/candidates.py
sed -i '/^# MATLAB: .*\.m\.$/d' configs/*.toml

# Settings for file types that are gone
sed -i '/^# MATLAB$/,/^temp_ue\/$/d' .gitignore
sed -i -E '/^\*\.(fig|mat|mdl|mdlp|mex\*|mlapp|mldatx|mlproj|mlx|p|sfx|sldd|slreqx|slmx|sltx|slxc|slx|slxp) /d' .gitattributes
sed -i 's/(MATLAB sources, map files, reference data)/(reference data, stored results, documents)/' pyproject.toml

# Instructions for agents
sed -i -E \
    -e 's/^This repository holds a MATLAB toolkit that designs and simulates Walker satellite constellations\. It is being$/This repository designs and simulates Walker satellite constellations: a C++ core (`src\/core`) with a Python package/' \
    -e 's/^ported to a C\+\+ core.*MATLAB is removed at the end\.$/(`src\/walkersim`). It replaced a MATLAB toolkit, which is in the history: `git show 235445d:<path>`./' \
    -e '/^\| The `\.m` files \|/d' \
    -e 's/^\| `port\/matlab_reference\/` \|.*$/| `tests\/reference\/data\/` | MATLAB'"'"'s own results, which the tests compare with. `docs\/reference_data.md` describes them. |/' \
    -e 's/^- Do not change or delete any `\.m` or `\.mat` file before task 24\.$/- Do not change the files in `tests\/reference\/data\/`./' \
    -e 's/`docs\/conventions\.md` and the MATLAB files the issue names/and `docs\/conventions.md`/' \
    AGENTS.md
sed -i 's/`PLAN\.md`, `docs\/conventions\.md` and the MATLAB files the issue names/`PLAN.md` and `docs\/conventions.md`/' .github/prompts/resume.prompt.md

# The README's note on the MATLAB toolkit
sed -i -e 's/^- The original MATLAB toolkit (.*$/- The MATLAB toolkit that this program replaced is in the history of the repository. Its last commit is `235445d`; release/' \
    -e 's/^  nothing above needs it\. It is removed with the last task.*$/  `v1.0.0` is the version that the paper cites. `tests\/reference\/data\/` keeps its results, and the tests compare with them./' README.md

# Documents that name MATLAB files as the source of something
sed -i 's/^MATLAB did, what the package does, and what that does to results\. /&The MATLAB files named here are those of commit `235445d`. /' docs/deviations.md
sed -i 's/^To start the port, use the prompt in `port\/KICKOFF\.md`\.$/The files under `port\/` named in this plan are in the history: `git show 6195ee4:port\/<file>`./' PLAN.md
```

By hand, because they are being rewritten anyway: "Now", "Next tasks" and the ThinkPad entries of `STATUS.md`, and the
sentence at the top of `PLAN.md` that says what this document is for now that the port is done.

## Check

```bash
git ls-files | grep -E '\.(m|mat)$|^(functions|plotting_scripts|validators|port)/'   # prints nothing
git grep -nE '\b[A-Za-z0-9_]+\.m\b' -- src configs tools README.md AGENTS.md .github   # prints nothing
git diff HEAD --stat -- tests/reference/data   # prints nothing
make && make check
```

`make check` must skip exactly what it skipped before, and pass as many tests as before less the 18 of
`test_matlab_originals.py`. Then commit, and look at the check on GitHub: it runs on a clone without history.

Names of `.m` and `.mat` files remain on purpose in `tests/reference/`, `docs/`, `PLAN.md` and the headers of three CSV files.
They say where a number or a rule came from.

## For the owner

- **Merge commit or squash**: see "Before". If it must be squashed, first tag `6195ee4` and push the tag.
- **A new repository without this history** would break the references to `235445d`, `6195ee4`, `5ac575c` and `v1.0.0`.
  Keep this one online, read-only, and name its address with the commits.
- **`simulation_output/`**, the runs behind the paper's filtering table, is on neither known machine nor in git. If it turns
  up, check out `235445d`, take `port/` from the last commit that has it, run the export's section `sweep_results`
  there and convert the result with `tools/convert_matlab_reference.py` of that commit.
- The history keeps the 92 MB of MATLAB files, so a full clone does not become smaller. `git clone --depth 1` does.

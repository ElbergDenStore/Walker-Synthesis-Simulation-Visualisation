# Taking MATLAB out of the repository

The last task of the port (issue 25, decisions D30 and D31). The tests no longer read anything of what goes, so this is
a deletion plus the sentences that would otherwise be wrong. It was rehearsed in a fresh clone, as written here: see "What the rehearsal
showed".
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
| `src/`, `third_party/`, `tests/`, `tools/`, `configs/`, `data/`, `docs/`, `deploy/` | the package and what it takes to run the website; MATLAB's results are in `tests/reference/data/` |
| `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, `PLAN.md` | |
| `pyproject.toml`, `uv.lock`, `CMakeLists.txt`, `CMakePresets.json`, `Makefile`, `.python-version`, `.clang-format` | |
| `.github/`, `.claude/`, `.gitignore`, `.gitattributes` | |

## Change

The commit to name is **`235445d`**: the author's last commit to the toolkit. No MATLAB file changed after it, it is on
`dev`, and `git show 235445d:<path>` prints any file.

```bash
# Settings for file types that are gone. /figures/ stays ignored: `walkersim figure` writes there.
sed -i -e 's/^# MATLAB$/# What `walkersim figure` draws/' \
    -e '/^\*\.asv$/d' -e '/^\*\.mlx$/d' -e '/^\*\.mlsx$/d' \
    -e '/^plotting_scripts\/\*\*\/figures\/$/d' -e '/^simulation_output\/$/d' -e '/^temp_ue\/$/d' .gitignore
sed -i '/^\*\.fig binary$/,/^$/d' .gitattributes
sed -i 's/(MATLAB sources, map files, reference data)/(reference data, stored results, documents)/' pyproject.toml

# Instructions for agents
sed -i -E \
    -e 's/^# Working on the port \(instructions for AI agents\)$/# Working on this repository (instructions for AI agents)/' \
    -e 's/^This repository holds a MATLAB toolkit that designs and simulates Walker satellite constellations\. It is being$/This repository designs and simulates Walker satellite constellations: a C++ core (`src\/core`) with a Python package/' \
    -e 's/^ported to a C\+\+ core.*MATLAB is removed at the end\.$/(`src\/walkersim`). It replaced a MATLAB toolkit, which is in the history: `git show 235445d:<path>`./' \
    -e '/^\| The `\.m` files \|/d' \
    -e 's/^\| `port\/matlab_reference\/` \|.*$/| `tests\/reference\/data\/` | MATLAB'"'"'s own results, which the tests compare with. `docs\/reference_data.md` describes them. |/' \
    -e 's/^- Do not change or delete any `\.m` or `\.mat` file before task 24\.$/- Do not change the files in `tests\/reference\/data\/`./' \
    -e 's/^- Fix a MATLAB bug in the port, and log it in `docs\/deviations\.md`: what MATLAB did, what the port does, the$/- Log a new difference from the MATLAB toolkit in `docs\/deviations.md`: what MATLAB did, what the program does, the/' \
    -e 's/`PLAN\.md`, `docs\/conventions\.md` and the MATLAB files the issue names/`PLAN.md` and `docs\/conventions.md`/' \
    -e 's/`port\/tasks\/`/`docs\/tasks\/`/' \
    -e 's/the name of the port branch/the name of the branch in `STATUS.md`/' \
    -e 's/<port branch>/<that branch>/' \
    -e 's/the port branch/the branch named in `STATUS.md`/' \
    -e 's/^  verified, MATLAB bugs found, and anything/  verified, and anything/' \
    AGENTS.md
sed -i -E \
    -e 's/`PLAN\.md`, `docs\/conventions\.md` and the MATLAB files the issue names/`PLAN.md` and `docs\/conventions.md`/' \
    -e 's/Start a work session on the port:/Start a work session:/' \
    -e 's/the port branch named in/the branch named in/' \
    -e 's/Carry on with the port while/Carry on with the work while/' \
    -e 's/^- What was measured against the MATLAB reference,/- What was measured against the reference data,/' \
    -e '/^- Every deviation from MATLAB\.$/d' \
    .github/prompts/*.prompt.md .claude/commands/*.md

# The note on the MATLAB toolkit, and the branch to clone before the pull request is merged
sed -i -e 's/^- The original MATLAB toolkit (.*$/- The MATLAB toolkit that this program replaced is in the history of the repository. Its last commit is `235445d`; release/' \
    -e 's/^  nothing above needs it\. It is removed with the last task.*$/  `v1.0.0` is the version that the paper cites. `tests\/reference\/data\/` keeps its results, and the tests compare with them./' \
    -e '/^git switch claude\/inspiring-bell-p4sltp$/d' \
    -e '/^The third line is needed until pull request 1 is merged/,/^$/d' README.md
sed -i -e '/^git switch claude\/inspiring-bell-p4sltp$/d' \
    -e 's/^The line with `git switch` is needed until pull request 1 is merged: .* has no website\. //' docs/server.md

# Documents that name MATLAB files as the source of something
sed -i 's/^when they are handed .*`matlab_link\.py` there\.$/&\nThe MATLAB files named below are those of commit `235445d`./' docs/deviations.md
sed -i -e 's/^To start the port, use the prompt in `port\/KICKOFF\.md`\.$/The files under `port\/` named in this plan are in the history: `git show 6195ee4:port\/<file>`./' \
    -e '/^port\/ .*the export script and the reference data; removed with MATLAB$/d' PLAN.md
```

Every line above changes something. If `git diff` shows a file unchanged, its text has moved on since the rehearsal: change it by hand.

By hand, because these two are rewritten anyway:

- `STATUS.md`: "Now", "What works", "Next tasks", the branch at the top and the ThinkPad entries. This finds the places:
  `grep -nE 'port/|functions/|cut-over|p4sltp|removing MATLAB|Removing MATLAB' STATUS.md`
- `PLAN.md`: the sentence at the top that says what this document is for, now that the port is done, and whatever
  `grep -nE '^port/|KICKOFF' PLAN.md` still finds. The decisions and the tables that name MATLAB files stay: they are the record.

## Check

```bash
git ls-files | grep -E '\.(m|mat)$|^(functions|plotting_scripts|validators|port)/'   # prints nothing
git grep -InE '\b[A-Za-z0-9_]+\.m\b' -- src configs tools deploy README.md AGENTS.md .github .claude   # prints nothing
git check-ignore figures/a.png   # prints figures/a.png
git diff HEAD --stat -- tests/reference/data   # prints nothing
git grep -InE 'port branch|p4sltp|port/' -- README.md AGENTS.md .github .claude docs/server.md   # prints nothing
make && make check
```

`make check` takes about a quarter of an hour. It must skip exactly what it skipped before, and pass as many tests as before less the 18 of
`test_matlab_originals.py`. Then commit, and look at the check on GitHub: it runs on a clone without history.

Names of `.m` and `.mat` files remain on purpose in `tests/reference/`, `docs/`, `PLAN.md` and the headers of three CSV files.
They say where a number or a rule came from.

## What the rehearsal showed

On 1 January 2027, in a throwaway clone of the port branch with the corrected documents of issue 63. Every block above was run as it stands.

| | Before | After |
|---|---|---|
| `make check` | 2681 passed, 51 skipped, 6 expected failures | 2663 passed, 51 skipped, 6 expected failures |

- The 18 tests less are those of `test_matlab_originals.py`. The skipped ones are the same, with the same reasons.
- The deletion takes 129 files. The `sed` lines change 12 files, and each expression in them changed something.
- The checks that are to print nothing printed nothing.
- **Left to do by hand**, and not done in the rehearsal: `STATUS.md` still names `port/`, `functions/data/`, the branch and the cut-over in
  about ten places. `PLAN.md` had nothing left that the `grep` above finds, but its first sentence.
- Not rehearsed: the merge into `dev`, the check on GitHub, a clone without history, and the ThinkPad.

## For the owner

- **Merge commit or squash**: see "Before". If it must be squashed, first tag `6195ee4` and push the tag.
- **A new repository without this history** would break the references to `235445d`, `6195ee4`, `5ac575c` and `v1.0.0`.
  Keep this one online, read-only, and name its address with the commits.
- **`simulation_output/`**, the runs behind the paper's filtering table, is on neither known machine nor in git. If it turns
  up, check out `235445d`, take `port/` from the last commit that has it, run the export's section `sweep_results`
  there and convert the result with `tools/convert_matlab_reference.py` of that commit.
- The history keeps the 92 MB of MATLAB files, so a full clone does not become smaller. `git clone --depth 1` does.

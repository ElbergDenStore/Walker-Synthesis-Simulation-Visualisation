# Working on the port (instructions for AI agents)

This repository holds a MATLAB toolkit that designs and simulates Walker satellite constellations. It is being
ported to a C++ core (`src/core`) with a Python package (`src/walkersim`). MATLAB is removed at the end.

## Where to look

| File | What it holds |
|---|---|
| `STATUS.md` | Where things stand today, the branch, what needs the user |
| `PLAN.md` | Why: decisions (D1, D2, ...), architecture, tolerance table, task table. Binding. |
| GitHub issues | The tasks. Each has its own "Done when". |
| `docs/conventions.md` | How code is written here. Binding. |
| `docs/api.md` | The public functions of the Python package, on one page |
| The `.m` files | The specification of what the port must do |
| `port/matlab_reference/` | MATLAB's own results, which the port is tested against. `export_log.txt` lists them. |

The repository is the memory. Write what you learn into these files, the issue or the commit message. Never
leave it only in a chat or in an agent's private memory.

Task N in `PLAN.md` is GitHub issue N+1. Commands and commits use the issue number.

The figure tasks also need two other repositories, read-only: `ElbergDenStore/MasterReportJacob` (the report)
and `ElbergDenStore/Optimal-Regional-LEO-Walker-NTN-Constellation-Synthesis---IEEE-Access-Template` (the paper).

## Commands

| Command | What it does |
|---|---|
| `make` | Sets up Python and builds the C++ core |
| `make lint` | Checks style, and that physics files contain no threading |
| `make check` | `make lint`, then every test |
| `uv run pytest tests/<file>` | Runs one test file |
| `python3 tools/tasks.py` | Lists the open tasks and names the next free one |
| `python3 tools/tasks.py show 12` | Prints issue 12 with its comments |
| `python3 tools/tasks.py claim 12` | Marks issue 12 as in progress |
| `python3 tools/tasks.py release 12` | Gives issue 12 back, unfinished |
| `python3 tools/tasks.py close 12 "comment"` | Closes issue 12, saying what was done |

The `make` commands exist once issue 3 (build skeleton) is closed.

Use `gh api` for anything else on GitHub. Cloud sessions refuse `gh issue`, `gh pr` and GraphQL.

## Rules

**Scope**
- Do one task at a time, and only that task. Report other problems; do not fix them on the side.
- Do not change or delete any `.m` or `.mat` file before task 24.
- Do not change the paper and report repositories.

**Correctness**
- Never make a test pass by weakening it: no looser tolerance, no skipping, no edited reference data.
- If a tolerance in `PLAN.md` cannot be met, measure by how much and report it. Loosening it takes a new
  decision row in `PLAN.md`, marked for the user.
- Never invent reference numbers. A test without its reference file is skipped and names the file.
- Fix a MATLAB bug in the port, and log it in `docs/deviations.md`: what MATLAB did, what the port does, the
  effect on results. Until that file exists, use "Known deviations" in `PLAN.md`.

**Readability**
- Readable code is a requirement. Follow `docs/conventions.md`.
- Cold read: before a task closes, an agent that has not seen the code reads each new file and explains it
  back. Rewrite whatever it gets wrong or cannot follow.

**Git**
- All work goes to the branch named in `STATUS.md`, and from there through one pull request into `dev`.
- Never push to `dev` or `main`. Never force-push. Never amend a pushed commit.
- Commit only your own files.
- Do not write AI model or vendor names into files or commit messages. The trailer lines your tool adds to a
  commit are the exception.

## Finishing a task

1. Go through the issue's "Done when" and check each point.
2. Run `make check`. It must be green.
3. Do the cold read.
4. Update `STATUS.md`: delete the task's line, add a line under "What works" if something new works. Replace
   text rather than adding to it.
5. Record a decision with real alternatives as a new row in `PLAN.md`.
6. Commit and push to the port branch. Put the measured numbers in the commit message.
7. Close the issue with `tools/tasks.py close` and a comment: what was done, the numbers, what is not verified.
8. When a milestone is complete, rewrite "Now" in `STATUS.md` and the pull request's description.

If you stop before the task is done, push what is sound, write what is left in a comment on the issue, and
release it.

## Working unattended

These rules apply when the user is away (`/autonomous`).

**Decisions**
- Never ask. Decide, write the assumption in the issue and the commit, and go on.
- Some decisions are the user's: a result that changes, a tolerance that cannot be met, anything under "After
  the port" in `PLAN.md`. Write the question and the options under "Needs the user" in `STATUS.md`. Stop that
  line of work and continue with the others.
- If GitHub refuses issues or pull requests, keep pushing the branch, keep the tasks as files in `port/tasks/`,
  and say so at the top of `STATUS.md`.

**One orchestrator, up to four workers**
- The session itself is the orchestrator. It plans, claims and hands out issues, reviews, merges, pushes and
  updates `STATUS.md`. It writes no kernel or figure code.
- Each task goes to one worker subagent, in its own git worktree. Workers may run at the same time when their
  tasks do not depend on each other and do not touch the same files.
- The person who starts the session names the model the workers run on.

**What the orchestrator tells a worker**
- The issue number, the name of the port branch, and the files it may touch.
- To read `AGENTS.md`, `PLAN.md`, `docs/conventions.md` and the MATLAB files the issue names before writing code.
- To run `git merge --ff-only <port branch>` first. A new worktree can start from an old commit.
- To commit in its worktree, and not to push, claim or close anything.
- To report: its branch and commits, what was measured against the reference, what is not done or not
  verified, MATLAB bugs found, and anything another task needs to know.

**What the orchestrator does with the result**
- Read the diff and check it against the issue. Send it back if it falls short.
- Merge it into the port branch, then follow "Finishing a task". Run `make check` after the merge, not only
  before it.

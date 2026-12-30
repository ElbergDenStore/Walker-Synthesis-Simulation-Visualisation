---
description: "Carry on with the port while the user is away: hand out tasks to workers, review, merge, report."
agent: "agent"
argument-hint: "The model the workers run on, then optionally what to focus on"
---
The user is away. Work through the open tasks until none is left that you can do. `AGENTS.md` is binding, above
all its section "Working unattended". This file gives the order of work.

**Start**
1. Follow steps 1 to 3 of `resume.prompt.md` (in this folder), with one change: do not ask. If the branch has
   diverged, merge the remote branch and go on. If a check fails, fixing it is the first job.
2. Read `PLAN.md` and `docs/conventions.md` in full.
3. The person who started the session names the worker model, in the argument or in their message. If they did
   not, use the model this session runs on, and say so in the report.
4. A task marked in progress may be left over from a session that ended. If neither its comments nor the
   branches show work from the last few hours, release it and treat it as free.

**Repeat**
1. Run `python3 tools/tasks.py` and pick the free tasks, at most four at a time.
2. Claim each one and give it to a worker. You are the orchestrator: you do not write kernels or figures.
3. When a worker returns, review its work, merge it and finish the task as `AGENTS.md` describes. Push after
   every finished task.
4. Start the next free task at once. Do not wait for the other workers.

**Decide, do not ask.** What only the user can decide goes under "Needs the user" in `STATUS.md`, with the
options. That line of work stops and the others go on.

**When time runs short**, tier 2 figures are what slips, never the tolerance table.

**Stop** when every open task is done or waits for the user. Then write the report, as your last message and in
the pull request's description:
- What was finished, one line per issue.
- What was measured against the MATLAB reference, with the numbers.
- Every deviation from MATLAB.
- What was skipped or not verified, and why.
- What needs the user: each question with its options, and each command to run.

Argument: $ARGUMENTS

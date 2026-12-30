# Starting the port

How to start the session that carries out `PLAN.md`, and the prompt to give it.

## Session set-up

- Repository `ElbergDenStore/Walker-Synthesis-Simulation-Visualisation` with write access.
- Read access to `ElbergDenStore/Kraken-CRPA` (the workflow to copy), `ElbergDenStore/MasterReportJacob`
  (the report) and the IEEE Access paper repository (the paper). The session attaches them itself.
- The Claude GitHub App needs permission to open pull requests and create issues on this repository. The
  planning session could push but not open a pull request. Without it the port keeps its tasks as files
  in `port/tasks/` instead of issues.
- `port/matlab_reference/` is committed on the plan's branch. Merge that branch into `dev` first, or start
  the session on it.
- Off-screen 3D rendering needs `apt-get update && apt-get install -y libosmesa6 libegl1 libgl1 xvfb`.
- `data.worldpop.org` and `celestrak.org` are blocked in the default cloud network. Neither is needed.

## Prompt

Replace `<worker model>` with the model the workers should run on before sending.

```
Carry out the port described in PLAN.md, from the first open task to the last, without asking me anything.
I will not be available until 3 January.

Read PLAN.md in full first; it holds the decisions, the tolerance table, the task list and the rules for
working unattended, and it is binding. Then:

1. Attach, read-only, ElbergDenStore/Kraken-CRPA, ElbergDenStore/MasterReportJacob and
   ElbergDenStore/Optimal-Regional-LEO-Walker-NTN-Constellation-Synthesis---IEEE-Access-Template.
   Copy Kraken-CRPA's way of working (AGENTS.md, STATUS.md, issues, /resume and /autonomous prompts,
   make targets). Do not copy its code style: PLAN.md's "Readable code" section is the standard.
2. Check that port/matlab_reference/ exists and read its export_log.txt. If it is missing, follow the rule
   in PLAN.md and say so at the top of STATUS.md.
3. Create one GitHub issue per row of PLAN.md's task table, with the row's "done when" and enough detail
   that a session with no context can do it. Use gh api; other gh commands are refused here.
4. You are the orchestrator: plan, hand out issues, review and merge; do not write the kernels or figures
   yourself. Give each task to a worker subagent, up to four at once, one per issue, each in its own
   worktree. Workers run on: <worker model>. Push to the working branch after every finished task and keep
   one pull request into dev open with a current summary.
5. Before closing a task, run make check and the cold read from PLAN.md.
6. When a decision is mine, write it under "Needs the user" in STATUS.md, stop that line of work and
   continue with the rest.
7. Finish with the final report PLAN.md describes: what landed, what was measured against the MATLAB
   reference and by how much, every deviation, what was skipped and why, and what I have to run myself.
```

## Picking it up later

Any later session, on any machine, starts with `/resume`: it reads `STATUS.md` and the open issues and
continues from there. `/autonomous` does the same and does not stop to ask.

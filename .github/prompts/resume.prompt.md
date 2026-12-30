---
description: "Start a work session on the port: read the state, take the next task, do it."
agent: "agent"
argument-hint: "Optional: the issue number to work on (default: the next free one)"
---
Start a work session. Do not rely on earlier chats: the repository is the record.

1. **Read** `AGENTS.md` and `STATUS.md` in full.
2. **Sync.** Run `git fetch` and switch to the port branch named in `STATUS.md`. If it is behind, run
   `git pull --ff-only`. If it has diverged, or local changes are in the way, stop and ask the user. If you
   pulled, read `STATUS.md` again.
3. **Build.** Run `make`, then `make check`, if the Makefile exists. If a check fails, tell the user: it is
   fixed before new work starts.
4. **Choose the task.** Run `python3 tools/tasks.py`. Take the issue given in the argument, or else the one it
   names as next. If `STATUS.md` or the list says the issue is in progress, another session may be on it: read
   its comments and ask the user. If no task is free, say what the open ones wait for.
5. **Claim it** with `python3 tools/tasks.py claim <issue>`. This also prints the task.
6. **Read what the task needs:** `PLAN.md`, `docs/conventions.md` and the MATLAB files the issue names.
7. **Say your plan** in at most 10 lines: the "Done when", the files you will touch, the test that will prove
   it, and open questions. Ask now if a decision is the user's.
8. **Do the task**, testing as you go. Then follow "Finishing a task" in `AGENTS.md`.
9. **Reply** in a few lines: what was done, what was measured, what is not verified, and the next task.

Argument: $ARGUMENTS

#!/usr/bin/env python3
"""List the port's tasks, which are GitHub issues, and claim, release or close one.

    python3 tools/tasks.py                     # the open tasks, and the next one to take
    python3 tools/tasks.py show 12             # issue 12 with its comments
    python3 tools/tasks.py claim 12            # mark issue 12 as being worked on
    python3 tools/tasks.py release 12          # give issue 12 back, unfinished
    python3 tools/tasks.py close 12 "comment"  # close issue 12, saying what was done

The number is always the issue number. Everything goes through `gh api` REST calls,
because cloud sessions refuse `gh issue` and GraphQL.
"""

import argparse
import json
import re
import socket
import subprocess
import sys
from dataclasses import dataclass

REPOSITORY = "ElbergDenStore/Walker-Synthesis-Simulation-Visualisation"
CLAIM_LABEL = "in-progress"
PAGE_SIZE = 100

# "Task 12 (M1): Visibility kernel" and the line below the heading "## Depends on"
TASK_TITLE = re.compile(r"Task (\d+) \((M\d)\): (.+)")
DEPENDS_ON = re.compile(r"## Depends on\s+Tasks? ([^.]+)\.")


@dataclass
class Task:
    """One task of PLAN.md's table, as its GitHub issue describes it."""

    issue: int
    number: int
    milestone: str
    name: str
    is_open: bool
    is_claimed: bool
    depends_on: list[int]  # task numbers, not issue numbers


def github(path: str, method: str = "GET", **fields: str):
    """Call GitHub's REST API for this repository and return the parsed answer."""
    command = ["gh", "api", "--method", method, f"repos/{REPOSITORY}/{path}"]
    for name, value in fields.items():
        command += ["--raw-field", f"{name}={value}"]
    answer = subprocess.run(command, capture_output=True, text=True, check=False)
    if answer.returncode != 0:
        sys.exit(f"GitHub refused {method} {path}: {answer.stderr.strip()}")
    return json.loads(answer.stdout) if answer.stdout.strip() else None


def github_list(path: str) -> list[dict]:
    """Return every entry of a GitHub list, page by page."""
    separator = "&" if "?" in path else "?"
    entries, page = [], 1
    while True:
        batch = github(f"{path}{separator}per_page={PAGE_SIZE}&page={page}")
        entries += batch
        if len(batch) < PAGE_SIZE:
            return entries
        page += 1


def is_claimed(issue: dict) -> bool:
    """Tell whether an issue carries the claim label."""
    return any(label["name"] == CLAIM_LABEL for label in issue["labels"])


def read_tasks(issues: list[dict]) -> list[Task]:
    """Turn the issues titled "Task N (Mx): ..." into tasks, in task order."""
    titles = {issue["number"]: TASK_TITLE.match(issue["title"]) for issue in issues}
    all_numbers = [int(title[1]) for title in titles.values() if title]
    tasks = []
    for issue in issues:
        title = titles[issue["number"]]
        if not title:
            continue
        number = int(title[1])
        dependencies = DEPENDS_ON.search(issue["body"] or "")
        if not dependencies:
            depends_on = []
        elif dependencies[1] == "all":
            depends_on = [other for other in all_numbers if other != number]
        else:
            depends_on = [int(n) for n in re.findall(r"\d+", dependencies[1])]
        tasks.append(
            Task(
                issue=issue["number"],
                number=number,
                milestone=title[2],
                name=title[3],
                is_open=issue["state"] == "open",
                is_claimed=is_claimed(issue),
                depends_on=depends_on,
            )
        )
    return sorted(tasks, key=lambda task: task.number)


def list_tasks() -> None:
    """Print the open tasks with what each still waits for, and the next free one."""
    issues = github_list("issues?state=all")
    tasks = read_tasks(issues)
    issue_of_open_task = {task.number: task.issue for task in tasks if task.is_open}
    next_issue = None

    print(f"{'issue':<7}{'milestone':<11}{'state':<24}task")
    for task in tasks:
        if not task.is_open:
            continue
        waits_for = [n for n in task.depends_on if n in issue_of_open_task]
        if task.is_claimed:
            state = "in progress"
        elif len(waits_for) > 3:
            state = f"waits for {len(waits_for)} tasks"
        elif waits_for:
            state = "waits for " + ", ".join(
                f"#{issue_of_open_task[n]}" for n in waits_for
            )
        else:
            state = "free"
            next_issue = next_issue or task.issue
        title = f"Task {task.number}: {task.name}"
        print(f"#{task.issue:<6}{task.milestone:<11}{state:<24}{title}")

    # Issues that are not tasks of the plan; GitHub lists pull requests here too.
    for issue in issues:
        is_task = TASK_TITLE.match(issue["title"])
        if issue["state"] == "open" and not is_task and "pull_request" not in issue:
            state = "in progress" if is_claimed(issue) else "free"
            print(f"#{issue['number']:<6}{'':<11}{state:<24}{issue['title']}")

    print(f"\n{len(tasks) - len(issue_of_open_task)} of {len(tasks)} tasks closed.")
    if next_issue:
        print(f"Next: python3 tools/tasks.py claim {next_issue}")
    else:
        print("Next: no task is free.")


def show(number: int) -> None:
    """Print an issue and its comments."""
    issue = github(f"issues/{number}")
    state = "in progress" if is_claimed(issue) else issue["state"]
    print(f"#{number} {issue['title']}  ({state})\n\n{issue['body']}")
    for comment in github_list(f"issues/{number}/comments"):
        author, day = comment["user"]["login"], comment["created_at"][:10]
        print(f"\n--- {author}, {day}\n{comment['body']}")


def comment_on(number: int, text: str) -> None:
    """Add a comment to an issue."""
    github(f"issues/{number}/comments", "POST", body=text)


def remove_claim(number: int) -> None:
    """Take the claim label off an issue, if it is there."""
    if is_claimed(github(f"issues/{number}")):
        github(f"issues/{number}/labels/{CLAIM_LABEL}", "DELETE")


def claim(number: int) -> None:
    """Mark an issue as being worked on, then print it."""
    issue = github(f"issues/{number}")
    if issue["state"] != "open":
        sys.exit(f"#{number} is closed.")
    if is_claimed(issue):
        sys.exit(f"#{number} is already in progress. See: tools/tasks.py show {number}")
    github(f"issues/{number}/labels", "POST", **{"labels[]": CLAIM_LABEL})
    comment_on(number, f"Claimed on {socket.gethostname()}.")
    show(number)


def release(number: int) -> None:
    """Give an issue back unfinished."""
    remove_claim(number)
    comment_on(number, "Released unfinished.")
    print(f"#{number} is free again.")


def close(number: int, comment: str) -> None:
    """Close a finished issue with a comment that says what was done."""
    comment_on(number, comment)
    remove_claim(number)
    github(f"issues/{number}", "PATCH", state="closed", state_reason="completed")
    print(f"#{number} is closed.")


def main() -> None:
    """Read the command line and run the chosen subcommand."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("list", help="the open tasks (the default)")
    for name in ("show", "claim", "release", "close"):
        command = commands.add_parser(name)
        command.add_argument("issue", type=int)
        if name == "close":
            command.add_argument("comment", help="what was done, with its numbers")
    arguments = parser.parse_args()

    if arguments.command == "show":
        show(arguments.issue)
    elif arguments.command == "claim":
        claim(arguments.issue)
    elif arguments.command == "release":
        release(arguments.issue)
    elif arguments.command == "close":
        close(arguments.issue, arguments.comment)
    else:
        list_tasks()


if __name__ == "__main__":
    main()

"""Test tools/tasks.py against a stand-in for GitHub, so no real issue is touched."""

import importlib.util
from pathlib import Path

import pytest

TASKS_FILE = Path(__file__).resolve().parents[2] / "tools" / "tasks.py"
spec = importlib.util.spec_from_file_location("tasks", TASKS_FILE)
tasks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tasks)


def make_issue(number, title, depends_on="Nothing", state="open", labels=()):
    """Build an issue the way GitHub returns it."""
    return {
        "number": number,
        "title": title,
        "body": f"## Depends on\n{depends_on}. Milestone M1.\n",
        "state": state,
        "labels": [{"name": name} for name in labels],
    }


class FakeGitHub:
    """Holds a few issues and records every call that would change one."""

    def __init__(self, issues):
        self.issues = {issue["number"]: issue for issue in issues}
        self.changes = []

    def __call__(self, path, method="GET", **fields):
        if method != "GET":
            self.changes.append((method, path, fields))
            return None
        if path.startswith("issues?"):
            return list(self.issues.values())
        if "/comments" in path:
            return []
        return self.issues[int(path.split("/")[1])]


@pytest.fixture
def github(monkeypatch):
    """Four tasks: one closed, one in progress, one waiting, and the last one."""
    fake = FakeGitHub(
        [
            make_issue(5, "Task 4 (M6): Last", "Tasks all"),
            make_issue(4, "Task 3 (M1): Waiting", "Tasks 1, 2"),
            make_issue(3, "Task 2 (M1): Running", "Tasks 1", labels=["in-progress"]),
            make_issue(2, "Task 1 (M0): Finished", state="closed"),
        ]
    )
    monkeypatch.setattr(tasks, "github", fake)
    return fake


def test_dependencies_are_read_from_the_issue_text(github):
    found = tasks.read_tasks(list(github.issues.values()))
    assert [task.depends_on for task in found] == [[], [1], [1, 2], [3, 2, 1]]


def test_a_waiting_task_is_not_offered(github, capsys):
    tasks.list_tasks()
    output = capsys.readouterr().out
    assert "Finished" not in output
    assert "waits for #3 " in output
    assert "Next: no task is free." in output


def test_a_task_is_offered_once_its_dependencies_are_closed(github, capsys):
    github.issues[3]["state"] = "closed"
    tasks.list_tasks()
    assert "Next: python3 tools/tasks.py claim 4" in capsys.readouterr().out


def test_a_claimed_task_cannot_be_claimed_again(github):
    with pytest.raises(SystemExit, match="already in progress"):
        tasks.claim(3)
    assert github.changes == []


def test_close_comments_removes_the_claim_and_closes(github):
    tasks.close(3, "Done: 5 tests pass.")
    assert github.changes == [
        ("POST", "issues/3/comments", {"body": "Done: 5 tests pass."}),
        ("DELETE", "issues/3/labels/in-progress", {}),
        ("PATCH", "issues/3", {"state": "closed", "state_reason": "completed"}),
    ]

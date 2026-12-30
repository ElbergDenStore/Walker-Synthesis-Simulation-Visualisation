"""What is recorded about the code that made a result."""

import pytest

from walkersim import provenance


@pytest.mark.parametrize(("status", "dirty"), [("", False), (" M PLAN.md", True)])
def test_git_state_says_whether_the_tree_was_dirty(
    monkeypatch: pytest.MonkeyPatch, status: str, dirty: bool
) -> None:
    answers = {"rev-parse": "1a2b3c", "status": status}
    monkeypatch.setattr(provenance, "_git", lambda *arguments: answers[arguments[0]])
    assert provenance.git_state() == {"commit": "1a2b3c", "dirty": dirty}


def test_git_state_is_empty_without_git(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    assert provenance.git_state() == {"commit": None, "dirty": None}

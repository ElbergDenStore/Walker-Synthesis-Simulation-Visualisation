"""Which code made a result: recorded next to every figure and in every run folder."""

import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

RECORDED_PACKAGES = ("walkersim", "numpy", "scipy", "matplotlib")


def git_state() -> dict[str, str | bool | None]:
    """Return the commit of the checkout this package runs from, and whether it had uncommitted changes.

    A new file that git does not ignore counts as a change. Both values are None outside a checkout.
    """
    try:
        return {"commit": _git("rev-parse", "HEAD"), "dirty": _git("status", "--porcelain") != ""}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def package_versions() -> dict[str, str]:
    """Return the versions of Python and of the packages that shape a result."""
    return {"python": platform.python_version()} | {name: version(name) for name in RECORDED_PACKAGES}


def _git(*arguments: str) -> str:
    """Run git in the folder of this file and return what it prints."""
    folder = Path(__file__).parent
    return subprocess.run(
        ["git", *arguments], cwd=folder, capture_output=True, text=True, check=True
    ).stdout.strip()

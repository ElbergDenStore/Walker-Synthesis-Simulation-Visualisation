"""The only place that writes a figure to disk: a PNG, and a JSON file that says how it was made."""

import dataclasses
import json
import platform
import subprocess
from collections.abc import Mapping
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.figure import Figure

from walkersim.plotting.style import RESOLUTION_DPI

RECORDED_PACKAGES = ("walkersim", "numpy", "scipy", "matplotlib")


def save_figure(
    figure: Figure,
    path: str | Path,
    *,
    command: str,
    config: Any,
    seed: int | None = None,
    notes: str | None = None,
) -> Path:
    """Write `figure` to `path` (a `.png`) and its sidecar next to it, and return the path of the PNG.

    `command` is the command line that makes the figure again. `config` is a dictionary or a dataclass with
    every setting that was used. `seed` is None when nothing was drawn at random. The sidecar has the same
    name as the PNG, ending in `.json`.
    """
    path = Path(path)
    if path.suffix != ".png":
        raise ValueError(f"figures are saved as .png only, not {path.name}")

    sidecar = {
        "command": command,
        "config": _as_dict(config),
        "seed": seed,
        "notes": notes,
        "git": git_state(),
        "versions": package_versions(),
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    sidecar_text = json.dumps(sidecar, indent=2, default=_to_json)

    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=RESOLUTION_DPI)
    path.with_suffix(".json").write_text(sidecar_text + "\n", encoding="utf-8")
    return path


def git_state() -> dict[str, str | bool | None]:
    """Return the commit of the checkout this package runs from, and whether it had uncommitted changes.

    A new file that git does not ignore counts as a change. Both values are None outside a checkout.
    """
    try:
        return {"commit": _git("rev-parse", "HEAD"), "dirty": _git("status", "--porcelain") != ""}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def package_versions() -> dict[str, str]:
    """Return the versions of Python and of the packages that shape a figure."""
    return {"python": platform.python_version()} | {name: version(name) for name in RECORDED_PACKAGES}


def _git(*arguments: str) -> str:
    """Run git in the folder of this file and return what it prints."""
    folder = Path(__file__).parent
    return subprocess.run(
        ["git", *arguments], cwd=folder, capture_output=True, text=True, check=True
    ).stdout.strip()


def _as_dict(config: Any) -> dict[str, Any]:
    if dataclasses.is_dataclass(config) and not isinstance(config, type):
        return dataclasses.asdict(config)
    if isinstance(config, Mapping):
        return dict(config)
    raise TypeError(f"config must be a dictionary or a dataclass, not {type(config).__name__}")


def _to_json(value: Any) -> Any:
    """Convert the values in a configuration that JSON does not know."""
    if isinstance(value, np.ndarray | np.generic):
        return value.tolist()
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"cannot write a {type(value).__name__} to the sidecar")

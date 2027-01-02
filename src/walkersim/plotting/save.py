"""The only place that writes a figure to disk: a PNG, and a JSON file that says how it was made."""

import dataclasses
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.figure import Figure

from walkersim.plotting.style import RESOLUTION_DPI
from walkersim.provenance import git_state, package_versions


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
    name as the PNG, ending in `.json`. An older figure is replaced; a JSON file of anything else is not.
    """
    path = Path(path)
    check_figure_path(path)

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
    # The layout is fitted while drawing. A map gets its shape in the first drawing, so only the second fits.
    figure.draw_without_rendering()
    figure.savefig(path, dpi=RESOLUTION_DPI)
    path.with_suffix(".json").write_text(sidecar_text + "\n", encoding="utf-8")
    return path


def check_figure_path(path: Path) -> None:
    """Raise ValueError or FileExistsError if no figure can be saved as `path`. Ask before a long computation.

    The name must end in `.png`, and the sidecar must not replace a file that is none: `summary.png` in the
    folder of a simulation would replace its `summary.json`.
    """
    if path.suffix != ".png":
        raise ValueError(f"figures are saved as .png only, not {path.name}")
    sidecar_path = path.with_suffix(".json")
    if sidecar_path.exists() and '"command":' not in sidecar_path.read_text(encoding="utf-8"):
        raise FileExistsError(
            f"{sidecar_path} is not of a figure, and {path.name} needs a file of that name beside it. Give "
            "the figure another name"
        )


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

"""Which file a check of `walkersim certify` may write.

A check writes a new file, or continues or replaces one that it made itself with the same settings. So it
never replaces another result, and a search that was stopped is not continued with another region or another
kind of constellation. What made `X.csv` is in `X.settings.json` beside it.
"""

import json
from pathlib import Path
from typing import Any

COMPANIONS = ("_layouts.csv", "_designs.csv")
"""Endings of the second file that some checks write beside the first."""


def claim_output(path: Path, settings: dict[str, Any]) -> None:
    """Write down that `path` is made with these settings, or raise FileExistsError if it is not free."""
    settings = json.loads(json.dumps(settings, default=str))  # as they will be read back
    settings_path = path.with_name(f"{path.stem}.settings.json")
    files = [path, path.with_suffix(".csv"), *(path.with_name(path.stem + end) for end in COMPANIONS)]
    existing = [file for file in files if file.exists()]
    if existing:
        if not settings_path.exists():
            raise FileExistsError(
                f"{existing[0]} exists, and there is no {settings_path.name} that says it was made by this "
                "check. Give another --output"
            )
        made_with = json.loads(settings_path.read_text(encoding="utf-8"))
        different = _differences(made_with, settings)
        if different:
            raise FileExistsError(
                f"{existing[0]} was made with other settings: {'; '.join(different)}. Give another --output"
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _differences(before: Any, now: Any, name: str = "") -> list[str]:
    """Return a phrase per setting that differs, with its name inside nested settings."""
    if isinstance(before, dict) and isinstance(now, dict):
        return [
            phrase
            for key in sorted(before.keys() | now.keys())
            for phrase in _differences(before.get(key), now.get(key), f"{name}.{key}" if name else key)
        ]
    return [] if before == now else [f"{name} was {before}, not {now}"]

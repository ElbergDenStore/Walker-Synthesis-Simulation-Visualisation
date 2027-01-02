"""The PNG and the sidecar that save_figure writes."""

import json
import struct
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from walkersim.plotting import save
from walkersim.plotting.sample import SAMPLE_CONFIG, make_style_sample


def png_size_px(path: Path) -> tuple[int, int]:
    """Return width and height, which a PNG holds in bytes 16 to 24."""
    header = path.read_bytes()[:24]
    assert header.startswith(b"\x89PNG")
    return struct.unpack(">II", header[16:24])


def test_png_and_sidecar_of_the_sample(tmp_path: Path) -> None:
    path = save.save_figure(
        make_style_sample(), tmp_path / "new/sample.png", command="make sample", config=SAMPLE_CONFIG, seed=7
    )
    assert png_size_px(path) == (1800, 1200)

    sidecar = json.loads((tmp_path / "new/sample.json").read_text(encoding="utf-8"))
    age = datetime.now(UTC) - datetime.fromisoformat(sidecar.pop("created_utc"))
    assert timedelta(0) <= age < timedelta(minutes=5)
    assert sidecar == {
        "command": "make sample",
        "config": SAMPLE_CONFIG,
        "seed": 7,
        "notes": None,
        "git": save.git_state(),
        "versions": save.package_versions(),
    }


def test_config_may_be_a_dataclass_with_numpy_values(tmp_path: Path) -> None:
    @dataclass
    class Config:
        orbit_height_m: np.float64
        latitudes_deg: np.ndarray

    config = Config(np.float64(1e6), np.array([54.6, 83.7]))
    save.save_figure(make_style_sample(), tmp_path / "a.png", command="", config=config)
    sidecar = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert sidecar["config"] == {"orbit_height_m": 1e6, "latitudes_deg": [54.6, 83.7]}


def test_only_png_is_allowed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="png only"):
        save.save_figure(make_style_sample(), tmp_path / "a.pdf", command="", config={})
    assert not list(tmp_path.iterdir())


def test_a_sidecar_replaces_only_a_sidecar(tmp_path: Path) -> None:
    for command in ("first", "second"):
        save.save_figure(make_style_sample(), tmp_path / "a.png", command=command, config={})
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["command"] == "second"

    summary = tmp_path / "summary.json"
    summary.write_text('{"seed": 1}', encoding="utf-8")  # as in the folder of a simulation
    with pytest.raises(FileExistsError, match="summary.json is not of a figure"):
        save.save_figure(make_style_sample(), tmp_path / "summary.png", command="", config={})
    assert summary.read_text(encoding="utf-8") == '{"seed": 1}'
    assert not (tmp_path / "summary.png").exists()

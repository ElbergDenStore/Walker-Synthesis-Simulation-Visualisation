"""A run folder gives back exactly what was saved, and says how the run was made."""

import dataclasses
import json
from dataclasses import replace
from pathlib import Path

import h5py
import numpy as np
import pytest

from tests.quick_presets import quick_preset
from walkersim.config import SimulationConfig
from walkersim.results import RESULT_GROUPS, load_run, save_run
from walkersim.simulate import simulate

WITH_LINK = quick_preset("default_walker_star")
# Few satellites, so that some cells have no link and hold NaN.
WITH_GAPS = replace(WITH_LINK, constellation=replace(WITH_LINK.constellation, num_planes=2))
NO_INTERFERENCE = replace(WITH_LINK, link=replace(WITH_LINK.link, interference="none"))
COVERAGE_ONLY = replace(WITH_LINK, link=None)
WITH_P618 = quick_preset("default_walker_delta")
WITH_P618 = replace(WITH_P618, link=replace(WITH_P618.link, frequency_Hz=20e9, use_P618=True))


def assert_equal(loaded: object, saved: object, name: str) -> None:
    """Compare two values of a result, field by field, with their types."""
    if dataclasses.is_dataclass(saved):
        assert type(loaded) is type(saved), name
        for field in dataclasses.fields(saved):
            assert_equal(getattr(loaded, field.name), getattr(saved, field.name), f"{name}.{field.name}")
    elif isinstance(saved, np.ndarray):
        assert loaded.dtype == saved.dtype, name
        np.testing.assert_array_equal(loaded, saved, err_msg=name)
    else:
        assert type(loaded) is type(saved) and loaded == saved, name


@pytest.mark.parametrize(
    "config",
    [WITH_LINK, WITH_GAPS, NO_INTERFERENCE, COVERAGE_ONLY, WITH_P618],
    ids=["link", "gaps", "no interference", "coverage only", "P.618"],
)
def test_loaded_run_equals_the_saved_one(config: SimulationConfig, tmp_path: Path) -> None:
    result = simulate(config)
    folder = save_run(result, config, tmp_path / "new" / "run")
    assert sorted(path.name for path in folder.iterdir()) == ["config.toml", "result.h5", "summary.json"]

    run = load_run(folder)
    assert run.config == config
    assert_equal(run.result, result, "result")

    assert run.result.summary.keys() == result.summary.keys() == run.details["summary"].keys()
    for name, value in result.summary.items():
        np.testing.assert_equal(run.result.summary[name], value, err_msg=name)
        written = run.details["summary"][name]
        assert written == (value if np.isfinite(value) else None), name


def test_every_dataset_names_its_unit_and_nothing_else_is_in_the_file(tmp_path: Path) -> None:
    folder = save_run(simulate(WITH_LINK), WITH_LINK, tmp_path)
    units = {}
    with h5py.File(folder / "result.h5") as file:
        assert set(file) == {"times_s", *RESULT_GROUPS}
        file.visititems(
            lambda name, item: units.update(
                {name: item.attrs["unit"]} if isinstance(item, h5py.Dataset) else {}
            )
        )
    assert units["times_s"] == "s"
    assert units["users/latitude_deg"] == "degrees"
    assert units["coverage/coverage_probability_pct"] == "%"
    assert units["service/num_visible"] == "1"
    assert units["service/slant_range_m"] == "m"
    assert units["link/budget/PFD_dBW_m2_MHz"] == "dBW/m^2/MHz"
    assert units["link/budget/carrier_density_dBm_Hz"] == "dBm/Hz"
    assert units["link/budget/SINR_dB"] == "dB"
    assert units["link/throughput/throughput_bit_s"] == "bit/s"
    assert units["link/setup/max_EIRP_dBm"] == "dBm"
    assert units["link/setup/beam_grid/element_gain_dBi"] == "dBi"
    assert units["link/sky_temperature_K"] == "K"


def test_summary_file_says_how_the_run_was_made(tmp_path: Path) -> None:
    random_users = replace(COVERAGE_ONLY.users, kind="random", seed=5)
    config = replace(COVERAGE_ONLY, users=random_users)
    result = simulate(config, num_threads=2)
    folder = save_run(result, config, tmp_path)
    details = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    assert details["seed"] == 5
    assert (details["num_ues"], details["num_time_steps"], details["num_threads"]) == (6, 60, 2)
    assert details["wall_time_s"].keys() == {"setup", "visibility"}
    assert details["num_host_cpus"] >= 1
    assert details["git"].keys() == {"commit", "dirty"}
    assert "numpy" in details["versions"]


def test_a_run_is_only_replaced_on_request(tmp_path: Path) -> None:
    result = simulate(COVERAGE_ONLY)
    save_run(result, COVERAGE_ONLY, tmp_path)
    (tmp_path / "figure.png").touch()
    with pytest.raises(FileExistsError, match="already holds a run"):
        save_run(result, COVERAGE_ONLY, tmp_path)

    longer = replace(COVERAGE_ONLY, duration_s=7200.0)
    save_run(simulate(longer), longer, tmp_path, overwrite=True)
    assert len(load_run(tmp_path).result.times_s) == 121
    assert (tmp_path / "figure.png").exists()


def test_a_run_of_another_version_is_refused_with_a_way_out(tmp_path: Path) -> None:
    folder = save_run(simulate(COVERAGE_ONLY), COVERAGE_ONLY, tmp_path)
    details = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    del details["result_version"]  # as before the version was written
    (folder / "summary.json").write_text(json.dumps(details), encoding="utf-8")
    with pytest.raises(ValueError, match="another version of walkersim.*Simulate .*config.toml again"):
        load_run(folder)

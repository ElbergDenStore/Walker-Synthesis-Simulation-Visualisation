"""Every file of MATLAB's reference results holds the variables that expected_inventory.py lists."""

import re
from types import SimpleNamespace
from typing import Any

import h5py
import numpy as np
import pytest

from tests.reference.expected_inventory import EXPECTED_CONTENT
from tests.reference.matlab_reference import REFERENCE_FOLDER


def describe(value: Any) -> str:
    """Name the type of a loaded value the way expected_inventory.py writes it."""
    if isinstance(value, np.ndarray):
        return f"{value.dtype} {value.shape}"
    if isinstance(value, list):
        return f"list of {len(value)}"
    if isinstance(value, SimpleNamespace):
        return "struct"
    return type(value).__name__


def look_up(content: SimpleNamespace, path: str) -> Any:
    """Follow a path such as "epochs[0].time_steps_s" into the content of a file."""
    value: Any = content
    for index, field in re.findall(r"\[(\d+)\]|(\w+)", path):
        value = value[int(index)] if index else getattr(value, field)
    return value


@pytest.mark.parametrize("name", EXPECTED_CONTENT)
def test_file_holds_the_expected_variables(matlab_reference, name):
    content = matlab_reference(name)
    expected = EXPECTED_CONTENT[name]
    top_level = {path for path in expected if not re.search(r"[.\[]", path)}
    assert set(vars(content)) == top_level
    assert {path: describe(look_up(content, path)) for path in expected} == expected


def test_no_reference_file_is_unlisted():
    assert {path.stem for path in REFERENCE_FOLDER.glob("*.h5")} <= set(EXPECTED_CONTENT)


def test_missing_file_skips_and_names_the_file(matlab_reference):
    with pytest.raises(pytest.skip.Exception, match=r"^no reference: not_exported\.h5$"):
        matlab_reference("not_exported")


@pytest.mark.parametrize("path", sorted(REFERENCE_FOLDER.glob("*.h5")), ids=lambda path: path.stem)
def test_every_file_says_where_it_came_from(path):
    with h5py.File(path) as file:
        assert set(file.attrs) == {
            "source_file",
            "source_commit",
            "written_by",
            "matlab_version",
            "written_local_time",
        }


def test_arrays_are_read_only(matlab_reference):
    with pytest.raises(ValueError, match="read-only"):
        matlab_reference("analytical_star").planes[0, 0] = 0


def test_positions_are_stored_as_xyz_satellite_time(matlab_reference):
    """The norm over the first axis is the orbit radius for every satellite and time."""
    propagation = matlab_reference("propagation")
    for design in ("delta", "star"):
        orbit_radius_m = 6378.137e3 + getattr(propagation, design).Orbit_height
        for epoch in propagation.epochs:
            radius_m = np.linalg.norm(getattr(epoch, f"{design}_fast_ecef"), axis=0)
            np.testing.assert_allclose(radius_m, orbit_radius_m, rtol=1e-12)


def test_visibility_is_stored_as_ue_time(matlab_reference):
    """Averaging Num_visible >= 1 over the second axis gives the stored coverage of each UE."""
    geometry = matlab_reference("simulator_geometry")
    runs = [run for run in vars(geometry).values() if isinstance(run, SimpleNamespace)]
    assert len(runs) == 8
    for run in runs:
        coverage_percent = 100 * np.mean(run.Num_visible >= 1, axis=1)
        np.testing.assert_allclose(coverage_percent, run.prob_coverage, rtol=1e-14)
        assert run.worst_coverage_percent == run.prob_coverage.min()


def test_gridsearch_stages_ran_on_the_survivors_of_the_stage_before(matlab_reference):
    """With fewer survivors than max_stage3_runs, no survivor was left out of stage 3."""
    ladder = matlab_reference("gridsearch_ladder")
    for design in (ladder.delta, ladder.star):
        np.testing.assert_array_equal(design.grid[:, 0] * design.grid[:, 1], design.grid[:, 4])
        reached_stage2 = ~np.isnan(design.coverage_stage2)
        reached_stage3 = ~np.isnan(design.coverage_stage3)
        np.testing.assert_array_equal(reached_stage2, design.coverage_stage1 >= 99)
        np.testing.assert_array_equal(reached_stage3, design.coverage_stage2 >= 99.9)

"""Walker elements, Kepler propagation and both Earth frames against propagation.mat (PLAN.md tolerances)."""

from collections.abc import Callable
from datetime import UTC, datetime
from types import SimpleNamespace

import numpy as np
import pytest

from tests.iau_2006_rotation import inertial_to_ecef_iau_2006
from tests.reference.matlab_inputs import create_propagator, earth_rotation, seam_ratio
from walkersim import _core, propagation
from walkersim.reference import earth_frame, kepler, walker_elements

FAST_ECEF_TOLERANCE_m = 0.05
TOOLBOX_INERTIAL_TOLERANCE_m = 1.0
# The plan allows 10 m. Measured: 9.8 mm, of which all but 2 mm is MATLAB's rounding of the date (last test).
TOOLBOX_ECEF_TOLERANCE_m = 0.02

IMPLEMENTATIONS = ["numpy twin", "C++ kernel"]
DESIGNS = ["delta", "star"]
EPOCHS = [0, 1]


@pytest.fixture
def reference(matlab_reference: Callable[[str], SimpleNamespace]) -> SimpleNamespace:
    return matlab_reference("propagation")


def orbits_of(reference: SimpleNamespace, design: str, implementation: str) -> list:
    """Return the orbits of the exported design `delta` or `star`."""
    module = walker_elements if implementation == "numpy twin" else propagation
    exported = getattr(reference, design)
    size = (
        exported.Orbit_height,
        exported.Inclination,
        int(exported.Num_planes),
        int(exported.Sats_per_plane),
    )
    if design == "delta":
        return module.walker_delta_orbits(*size, int(exported.Phasing))
    ratio = seam_ratio(size[0], size[3], exported.Min_latitude_deg, exported.Min_elevation_UE)
    if implementation == "numpy twin":
        return walker_elements.walker_star_orbits(*size, ratio)
    return propagation.walker_star_orbits_with_seam(*size, ratio)


def positions(
    reference: SimpleNamespace, design: str, epoch: int, implementation: str, frame: str = "equator_of_date"
) -> tuple[np.ndarray, np.ndarray]:
    """Return the port's inertial and Earth-fixed positions for one exported case.

    With `equator_of_date` the Earth turns by MATLAB's two numbers (`earth_rotation`).
    """
    orbits = orbits_of(reference, design, implementation)
    seconds = reference.epochs[epoch].time_steps_s
    start = datetime.fromtimestamp(reference.start_times_posix[epoch], UTC)
    if implementation == "numpy twin":
        if frame == "iau_2006":
            rotations = inertial_to_ecef_iau_2006(propagation.utc_epoch(start), seconds)
        else:
            turn = earth_rotation(start)
            rotations = earth_frame.uniform_rotation(turn.angle_at_epoch_rad, turn.rate_rad_s, seconds)
        return kepler.positions_inertial(orbits, seconds), kepler.positions_ecef(orbits, seconds, rotations)
    propagator = create_propagator("kepler", orbits, start, frame)
    return propagator.positions_inertial(seconds), propagator.positions_ecef(seconds)


def largest_distance_m(positions_m: np.ndarray, exported_m: np.ndarray) -> float:
    """Compare `[time, satellite, xyz]` with the export's `[xyz, satellite, time]`."""
    exported_m = exported_m.transpose(2, 1, 0)
    assert positions_m.shape == exported_m.shape
    return np.linalg.norm(positions_m - exported_m, axis=-1).max()


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
@pytest.mark.parametrize("design", DESIGNS)
@pytest.mark.parametrize("epoch", EPOCHS)
def test_ecef_positions_match_the_fast_math_code(
    reference: SimpleNamespace, design: str, epoch: int, implementation: str
) -> None:
    _, ecef = positions(reference, design, epoch, implementation)
    exported = getattr(reference.epochs[epoch], f"{design}_fast_ecef")
    assert largest_distance_m(ecef, exported) < FAST_ECEF_TOLERANCE_m


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
@pytest.mark.parametrize("design", DESIGNS)
@pytest.mark.parametrize("epoch", EPOCHS)
def test_inertial_positions_match_the_toolbox(
    reference: SimpleNamespace, design: str, epoch: int, implementation: str
) -> None:
    inertial, _ = positions(reference, design, epoch, implementation)
    exported = getattr(reference.epochs[epoch], f"{design}_kepler_inertial")
    assert largest_distance_m(inertial, exported) < TOOLBOX_INERTIAL_TOLERANCE_m


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
@pytest.mark.parametrize("design", DESIGNS)
def test_every_satellite_starts_where_matlab_puts_it(
    reference: SimpleNamespace, design: str, implementation: str
) -> None:
    inertial, ecef = positions(reference, design, 0, implementation)
    exported = reference.epochs[0]
    fast_ecef = getattr(exported, f"{design}_fast_ecef")[:, :, :1]
    toolbox_inertial = getattr(exported, f"{design}_kepler_inertial")[:, :, :1]
    assert largest_distance_m(ecef[:1], fast_ecef) < FAST_ECEF_TOLERANCE_m
    assert largest_distance_m(inertial[:1], toolbox_inertial) < TOOLBOX_INERTIAL_TOLERANCE_m


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
@pytest.mark.parametrize("design", DESIGNS)
@pytest.mark.parametrize("epoch", EPOCHS)
def test_ecef_positions_match_the_toolbox(
    reference: SimpleNamespace, design: str, epoch: int, implementation: str
) -> None:
    _, ecef = positions(reference, design, epoch, implementation, frame="iau_2006")
    exported = getattr(reference.epochs[epoch], f"{design}_kepler_ecef")
    assert largest_distance_m(ecef, exported) < TOOLBOX_ECEF_TOLERANCE_m


@pytest.mark.parametrize("design", DESIGNS)
@pytest.mark.parametrize("epoch", EPOCHS)
def test_the_toolbox_rounds_dates_to_one_number(reference: SimpleNamespace, design: str, epoch: int) -> None:
    """A Julian date in one double is good to 20 microseconds, in which the Earth turns a satellite by 1 cm.

    Rounded the same way, the port's positions are within 2 mm of the toolbox's.
    """
    inertial, _ = positions(reference, design, epoch, "C++ kernel")
    exported = reference.epochs[epoch]
    rounded_dates = reference.start_times_juliandate[epoch] + exported.time_steps_s / 86400
    rotations = [
        _core.inertial_to_ecef(_core.Iau2006(_core.UtcEpoch(date, 0.0)), 0.0) for date in rounded_dates
    ]
    ecef = np.einsum("tij,tsj->tsi", rotations, inertial)
    assert largest_distance_m(ecef, getattr(exported, f"{design}_kepler_ecef")) < 0.002

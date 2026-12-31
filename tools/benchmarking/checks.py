"""Is a result still the right one? A case describes its result in a few numbers, which are compared with
the numbers stored in `expected/<case>.json`.

Two kinds of number:

- `Same`: whatever is counted or chosen, such as the time step of a gap or the list of passing designs. It
  must be identical.
- `Near`: whatever is measured, such as a position. A rewritten formula rounds differently, so each number may
  differ by a tolerance, which the case states with its reason.

Large arrays are not stored. `counts` and `measurements` reduce them to a few numbers that change if any
element does.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

EXPECTED_FOLDER = Path(__file__).parent / "expected"

NUM_SAMPLES = 8
"""How many elements of an array of measurements are stored as they are."""


@dataclass(frozen=True)
class Same:
    """A value that must be identical: anything JSON can hold, except a floating-point result."""

    value: Any


@dataclass(frozen=True)
class Near:
    """Numbers of which each may differ by `tolerance`, in their own unit."""

    value: list[float]
    tolerance: float


Description = Mapping[str, Same | Near]
"""A result in a few numbers, each with its name."""


def counts(name: str, integers: np.ndarray) -> Description:
    """Describe an array of integers: its sum, for the reader, and a hash that any change of any element
    changes."""
    integers = np.ascontiguousarray(integers, dtype="<i8")
    digest = hashlib.sha256(integers.tobytes()).hexdigest()[:16]
    return {name: Same({"shape": list(integers.shape), "sum": int(integers.sum()), "sha256": digest})}


def measurements(name: str, values: np.ndarray, tolerance: float) -> Description:
    """Describe an array of floating-point results, in which NaN means "none".

    `<name>_samples` are a few elements. `<name>_signed_mean` is the mean over all elements, each with a fixed
    random sign. If every element is within the tolerance, so is this mean; one element that is wrong by more
    than the tolerance times the number of elements shows, and so do two that changed places.
    """
    values = np.asarray(values, dtype=float).ravel()
    is_number = ~np.isnan(values)
    sign = np.random.default_rng(0).choice([-1.0, 1.0], values.size)
    signed_mean = float(np.mean(sign * np.where(is_number, values, 0)))
    samples = values[is_number]
    samples = samples[np.linspace(0, samples.size - 1, min(NUM_SAMPLES, samples.size)).astype(int)]
    return {
        **counts(f"{name}_exists", is_number),
        f"{name}_samples": Near(samples.tolist(), tolerance),
        f"{name}_signed_mean": Near([signed_mean], tolerance),
    }


def differences(found: Description, expected: Mapping[str, Any]) -> list[str]:
    """Return one line per number that is not as expected; none if the result is right."""
    problems = [f"{name}: expected, but not in the result" for name in expected if name not in found]
    for name, quantity in found.items():
        if name not in expected:
            problems.append(f"{name}: no expected value is stored")
        elif isinstance(quantity, Same) and quantity.value != expected[name]:
            problems.append(f"{name}: {_short(quantity.value)}, expected {_short(expected[name])}")
        elif isinstance(quantity, Near) and not _is_near(quantity, expected[name]):
            problems.append(
                f"{name}: {_short(quantity.value)}, expected {_short(expected[name])} "
                f"within {quantity.tolerance:g}"
            )
    return problems


def _is_near(quantity: Near, expected: list[float]) -> bool:
    if len(quantity.value) != len(expected):
        return False
    difference = np.abs(np.subtract(quantity.value, expected))
    return bool(np.all(difference <= quantity.tolerance))  # false for NaN


def _short(value: Any) -> str:
    text = json.dumps(value)
    return text if len(text) <= 200 else text[:200] + "..."


def read_expected(case_name: str) -> dict[str, Any]:
    """Return the stored numbers of a case. Without a file there are none, and the check fails."""
    path = EXPECTED_FOLDER / f"{case_name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_expected(case_name: str, description: Description) -> Path:
    """Store a description as the right one, with one line per name."""
    path = EXPECTED_FOLDER / f"{case_name}.json"
    lines = [f"  {json.dumps(name)}: {json.dumps(quantity.value)}" for name, quantity in description.items()]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    return path

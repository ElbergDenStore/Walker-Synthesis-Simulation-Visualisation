"""The fixture through which tests reach the MATLAB reference export."""

from collections.abc import Callable
from types import SimpleNamespace

import pytest

from tests.reference.matlab_reference import load_matlab_reference


@pytest.fixture(scope="session")
def matlab_reference() -> Callable[[str], SimpleNamespace]:
    """Return a function that loads one export file by name and skips the test if it is absent."""

    def load(name: str) -> SimpleNamespace:
        try:
            return load_matlab_reference(name)
        except FileNotFoundError:
            pytest.skip(f"no reference: {name}.mat")

    return load

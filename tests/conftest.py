"""Skip the comparisons with MATLAB's results when these are not in the checkout."""

from pathlib import Path

import pytest

REFERENCE_TESTS = Path(__file__).parent / "reference"
REFERENCE_DATA = REFERENCE_TESTS / "data"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if REFERENCE_DATA.is_dir():
        return
    skip = pytest.mark.skip(reason=f"no reference: {REFERENCE_DATA} does not exist")
    for item in items:
        if item.path.is_relative_to(REFERENCE_TESTS):
            item.add_marker(skip)

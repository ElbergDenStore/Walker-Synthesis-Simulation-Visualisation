"""The compiled module walkersim._core."""

from importlib.metadata import version

from walkersim import _core


def test_core_was_compiled_for_the_installed_version() -> None:
    assert _core.version() == version("walkersim")

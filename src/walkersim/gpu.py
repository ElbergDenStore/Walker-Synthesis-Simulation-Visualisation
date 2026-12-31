"""Which GPUs there are, and the coverage simulation on one of them.

    simulate_coverage(propagator, latitude_deg, longitude_deg, times_s, 20.0, device="gpu")

That one argument, in `walkersim.coverage` and `walkersim.simulate`, is all a user of the package needs; this
module is what is behind it. The counts are the same as on the processor. docs/gpu.md says how to build the
GPU part, which is not in the package by default, and why the counts are the same.

A device has the name that its OpenCL driver gives it. Besides GPUs there can be OpenCL drivers that run on
the processor (PoCL), which is how the GPU part is tested on a machine without a GPU.
"""

from collections.abc import Callable
from functools import partial

import numpy as np

try:
    import walkersim._gpu as _gpu
except ImportError as error:
    _gpu, _import_error = None, error

CPU = "cpu"
"""The C++ kernel on the processor, without OpenCL: always there, and the default."""
ANY_GPU = "gpu"
"""The first GPU in `devices()`."""


def devices() -> list["_gpu.DeviceDescription"]:
    """Return the OpenCL devices of this machine.

    Each has `name`, `platform`, `driver_version`, `is_gpu` and `has_double_precision`. Raises LookupError if
    the package was built without the GPU part.
    """
    if _gpu is None:
        raise LookupError(f"walkersim was built without its GPU part, see docs/gpu.md ({_import_error})")
    return _gpu.devices()


def coverage_kernel(device: str) -> Callable[..., dict[str, np.ndarray]]:
    """Return the function that does the work of `_core.simulate_coverage` on a device.

    `device` is `ANY_GPU` or the name of one in `devices()`. Raises LookupError if there is no such device.
    """
    index = device_index(device)
    return partial(_gpu.simulate_coverage, index)


def device_index(device: str) -> int:
    """Return the place of a device in `devices()`. Of several that match, the first."""
    found = devices()
    for index, description in enumerate(found):
        if description.name == device or (device == ANY_GPU and description.is_gpu):
            return index
    names = ", ".join(repr(description.name) for description in found) or "none"
    raise LookupError(f"no OpenCL device {device!r}, see docs/gpu.md; the devices found are: {names}")

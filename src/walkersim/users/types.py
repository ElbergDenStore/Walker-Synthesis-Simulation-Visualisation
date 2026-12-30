"""The set of users that every generator returns."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Users:
    """Positions of the UEs, both arrays `[ue]`. Latitudes are WGS84 geodetic, at height 0."""

    latitude_deg: np.ndarray
    longitude_deg: np.ndarray

    def __len__(self) -> int:
        """Return the number of UEs."""
        return len(self.latitude_deg)

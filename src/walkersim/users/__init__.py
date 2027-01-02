"""User equipments (UEs) on the ground: where the users of a simulation are.

`DISTRIBUTIONS` has every way to spread them, by the name that a configuration uses, and `place_users` applies
one. The functions named here are those that the package also calls without a configuration.
`walkersim.users.population` is not among them because it needs rasterio, which is only installed with the
`population` extra.
"""

from walkersim.users.distributions import DISTRIBUTIONS, Distribution, place_users
from walkersim.users.equal_area import equal_area_users
from walkersim.users.excluded import users_outside
from walkersim.users.random import random_users
from walkersim.users.spiral import spiral_users
from walkersim.users.types import Users

__all__ = [
    "DISTRIBUTIONS",
    "Distribution",
    "Users",
    "equal_area_users",
    "place_users",
    "random_users",
    "spiral_users",
    "users_outside",
]

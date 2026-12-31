"""User equipments (UEs) on the ground: where the users of a simulation are.

`equal_area_users` spreads them evenly in rows, `spiral_users` evenly with a latitude for each, `random_users`
draws them at random. `population_users`, in `walkersim.users.population`, draws them where people live. It is
imported from its own module because it needs rasterio, which is only installed with the `population` extra.
`DISTRIBUTIONS` lists them by the name that a configuration uses.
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

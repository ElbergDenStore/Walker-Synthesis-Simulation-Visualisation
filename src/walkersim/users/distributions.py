"""The ways to spread users over a region, by name: the choices of `kind` in a configuration's `[users]`.

    DISTRIBUTIONS["random"].place((54.6, 83.7), (-73.2, 33.5), num_ues=500, seed=1)

Everything that differs between distributions is said here, so that the configuration, the simulation, the
run folders and the figures need not know their names. How to add one is in docs/conventions.md, "Adding a
user distribution".
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from walkersim.users.equal_area import equal_area_users
from walkersim.users.excluded import Box, users_outside
from walkersim.users.random import random_users
from walkersim.users.spiral import spiral_users
from walkersim.users.types import Users


@dataclass(frozen=True)
class Distribution:
    """One way to spread users."""

    place: Callable[..., Users]
    """Takes the latitude and the longitude range, and then the `settings` by name. Its docstring says where
    it puts the users."""
    settings: tuple[str, ...]
    """The fields of `UserConfig` that it needs; optional ones that it does not need are refused. If
    `excluded_boxes` is not among them, whoever stands in one of the boxes is left out afterwards."""
    label: str
    """What the title of a figure calls the users, after their number: "500 Equal-Area"."""

    @property
    def is_random(self) -> bool:
        """Whether the places are drawn at random, and so depend on the seed."""
        return "seed" in self.settings


def _population_users(
    latitude_range_deg: Sequence[float],
    longitude_range_deg: Sequence[float],
    *,
    population_file: str,
    people_per_ue: float,
    seed: int,
    excluded_boxes: Sequence[Box],
) -> Users:
    """Return users at random places where people live. Needs rasterio, from the extra `population`."""
    from walkersim.users.population import population_users

    return population_users(
        population_file, latitude_range_deg, longitude_range_deg, people_per_ue, seed, excluded_boxes
    ).users


DISTRIBUTIONS: dict[str, Distribution] = {
    "equal_area": Distribution(equal_area_users, ("num_ues",), "Equal-Area"),
    "spiral": Distribution(spiral_users, ("num_ues",), "Spiral"),
    "random": Distribution(random_users, ("num_ues", "seed"), "Random"),
    "population": Distribution(
        _population_users, ("people_per_ue", "population_file", "seed", "excluded_boxes"), "by Population"
    ),
}


def place_users(
    config: Any, latitude_range_deg: Sequence[float], longitude_range_deg: Sequence[float]
) -> Users:
    """Place the users that a `UserConfig` describes in a region."""
    distribution = DISTRIBUTIONS[config.kind]
    settings = {name: getattr(config, name) for name in distribution.settings}
    users = distribution.place(latitude_range_deg, longitude_range_deg, **settings)
    return users if "excluded_boxes" in settings else users_outside(config.excluded_boxes, users)

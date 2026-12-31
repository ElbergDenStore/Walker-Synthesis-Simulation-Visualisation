"""Read Walker constellations from CSV files such as data/optimal_constellations.csv."""

import csv
from dataclasses import dataclass
from pathlib import Path

from walkersim.exact_coverage.exact_check import Design


@dataclass(frozen=True)
class WalkerDesign:
    """One constellation of a sweep."""

    orbit_height_km: float
    num_planes: int
    sats_per_plane: int
    inclination_deg: float
    phasing: float

    @property
    def num_sats(self) -> int:
        """Number of satellites in the constellation."""
        return self.num_planes * self.sats_per_plane

    def to_check(self) -> Design:
        """Return the constellation, a Walker Delta, for the exact check."""
        return Design(
            "delta",
            self.orbit_height_km * 1e3,
            self.inclination_deg,
            self.num_planes,
            self.sats_per_plane,
            self.phasing,
        )


def read_designs(path: Path, constellation_type: str) -> list[WalkerDesign]:
    """Return the constellations of one type, lowest orbit first. Lines starting with # are comments."""
    with path.open(newline="", encoding="utf-8") as file:
        rows = csv.DictReader(line for line in file if not line.startswith("#"))
        designs = [
            WalkerDesign(
                orbit_height_km=float(row["orbit_height_km"]),
                num_planes=int(row["num_planes"]),
                sats_per_plane=int(row["sats_per_plane"]),
                inclination_deg=float(row["inclination_deg"]),
                phasing=float(row["phasing"]),
            )
            for row in rows
            if row["constellation_type"] == constellation_type
        ]
    if not designs:
        raise ValueError(f"{path} has no constellation of type {constellation_type}")
    return sorted(designs, key=lambda design: design.orbit_height_km)


def design_at(designs: list[WalkerDesign], orbit_height_km: float) -> WalkerDesign:
    """Return the constellation at exactly this orbit height."""
    for design in designs:
        if design.orbit_height_km == orbit_height_km:
            return design
    raise ValueError(f"there is no constellation at {orbit_height_km:g} km")


def read_best_designs(path: Path) -> dict[float, WalkerDesign]:
    """Return the best design per orbit height (km) from a file of `walkersim certify every-layout`."""
    if not path.is_file():
        raise SystemExit(f"{path} is missing. It is part of the repository, not of an installed package.")
    with path.open(newline="", encoding="utf-8") as file:
        return {
            float(row["orbit_height_km"]): WalkerDesign(
                orbit_height_km=float(row["orbit_height_km"]),
                num_planes=int(row["best_num_planes"]),
                sats_per_plane=int(row["best_sats_per_plane"]),
                inclination_deg=float(row["best_inclination_deg"]),
                phasing=float(row["best_phasing"]),
            )
            for row in csv.DictReader(file)
        }

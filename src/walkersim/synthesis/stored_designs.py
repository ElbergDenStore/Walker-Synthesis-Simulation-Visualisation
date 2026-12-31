"""The smallest constellations that this program has found for the paper's region, by orbit height.

    config = load_preset("default_walker_delta")
    config = dataclasses.replace(config, constellation=stored_design("delta", 700))

They come from the altitude sweeps in data/sweeps/: continuous coverage from 54.6 to 83.7 degrees north at a
minimum elevation of 20 degrees. That folder is part of the repository, but not of an installed package.
"""

from pathlib import Path

from walkersim.config import ConstellationConfig
from walkersim.config.simulation import ConstellationKind
from walkersim.synthesis.sweep_files import read_sweep

SWEEP_FOLDERS = {
    "delta": Path(__file__).parents[3] / "data/sweeps/regional_delta",
    "star": Path(__file__).parents[3] / "data/sweeps/star",
}


def stored_design(kind: ConstellationKind, orbit_height_km: float) -> ConstellationConfig:
    """Return the smallest constellation of a kind at one orbit height of its sweep.

    The heights are 500 to 1200 km in steps of 10. Any other one is an error: a design for a neighbouring
    height can have gaps, so nothing is rounded or interpolated. `walkersim synthesize numerical` searches
    others.
    """
    folder = SWEEP_FOLDERS[kind]
    selected = {altitude.orbit_height_km: altitude.selected for altitude in read_sweep(folder).altitudes}
    design = selected.get(orbit_height_km)
    if design is None:
        heights = f"{min(selected):g} to {max(selected):g} km" if selected else "nothing"
        raise ValueError(f"no {kind} is stored for {orbit_height_km:g} km; {folder} has {heights}")
    return ConstellationConfig(
        kind=kind,
        orbit_height_m=orbit_height_km * 1e3,
        inclination_deg=design.inclination_deg,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=design.phasing if kind == "delta" else None,
    )

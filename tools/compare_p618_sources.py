"""Print the numbers in docs/p618_comparison.md: P.618 losses from ITU-Rpy and from two MATLAB releases.

The sources are the reference export (`p618.mat`, MATLAB R2026b), the older MATLAB results converted into
data/p618/, and ITU-Rpy with either the current or the previous editions of the ITU recommendations.

Run from the repository root (ITU-Rpy downloads its maps on first use):

    uv run python -m tools.compare_p618_sources
"""

from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace

import h5py
import itur
import numpy as np
from itur.models import itu618, itu676, itu840

from tests.reference.matlab_reference import REPOSITORY_ROOT, load_matlab_reference
from walkersim.link.p618 import load_table
from walkersim.link.p618_generation import attenuation_components_dB, sky_noise_temperature_K

AALBORG_deg = (57.0488, 9.9217)
SITES = ("Aalborg", "Nuuk", "Tromsø", "Longyearbyen", "Reykjavik", "Madrid", "Singapore")
COMPONENTS = ("gases", "clouds", "rain", "scintillation", "total")

# Editions as (P.618, P.676 gases, P.840 clouds). Everything else is the same in both.
CURRENT_EDITIONS = (14, 13, 9)
PREVIOUS_EDITIONS = (13, 12, 8)


def main() -> None:
    np.set_printoptions(precision=3, suppress=True, linewidth=120)
    compare_with_r2026b()
    compare_with_aalborg_study()
    compare_with_arctic_tables()
    print_totals_per_site()
    print_steps_from_old_to_new()


@contextmanager
def editions(p618: int, p676: int, p840: int) -> Iterator[None]:
    """Let ITU-Rpy use these editions inside a `with` block, then the current ones again."""
    models = (itu618, itu676, itu840)
    for model, edition in zip(models, (p618, p676, p840), strict=True):
        model.change_version(edition)
    try:
        yield
    finally:
        for model, edition in zip(models, CURRENT_EDITIONS, strict=True):
            model.change_version(edition)


def components_at_export_points(exceedance_pct: float = 1.0) -> np.ndarray:
    """Return ITU-Rpy's losses `[component, site, frequency, elevation]` at the points of p618.mat."""
    export = load_matlab_reference("p618")
    latitude_deg, longitude_deg = export.sites_lat_lon.T
    losses = [
        [attenuation_components_dB(latitude_deg, longitude_deg, frequency_Hz, elevation_deg, exceedance_pct)
         for elevation_deg in export.elevations_deg]
        for frequency_Hz in export.frequencies_Hz
    ]  # fmt: skip
    return np.moveaxis(losses, (0, 1), (2, 3))


def compare_with_r2026b() -> None:
    export = load_matlab_reference("p618")
    matlab_dB = np.stack([export.Ag_dB, export.Ac_dB, export.Ar_dB, export.As_dB, export.At_dB])
    iturpy_dB = components_at_export_points()
    sky_K = sky_noise_temperature_K(iturpy_dB[:3].sum(axis=0))

    print("Largest difference, ITU-Rpy (current editions) against MATLAB R2026b, all 140 points")
    for name, difference in zip(COMPONENTS, np.abs(iturpy_dB - matlab_dB), strict=True):
        print(f"  {name:14s} {difference.max():.2g} dB")
    print(f"  sky temperature {np.abs(sky_K - export.Tsky_K).max():.2g} K")
    explain_reported_components(export)


def explain_reported_components(export: SimpleNamespace) -> None:
    """Show that R2026b reports gases and clouds exceeded in 1 % of the year, but adds up those for 5 %."""
    latitude_deg, longitude_deg = export.sites_lat_lon.T
    # ITU-Rpy offers no public way to get the P.618-14 gas loss below 5 %.
    gases_dB = [
        [itur._compute_gaseous_attenuation_v14(
            latitude_deg, longitude_deg, frequency_Hz / 1e9, elevation_deg, 1.0, 0, "approx",
            rho=None, P=None, T=None, V_t=None)[0].value
         for elevation_deg in export.elevations_deg]
        for frequency_Hz in export.frequencies_Hz
    ]  # fmt: skip
    gases_dB = np.moveaxis(gases_dB, (0, 1), (1, 2))
    # P.618-13 combined with the current cloud edition gives the cloud loss for 1 %.
    with editions(13, 13, 9):
        clouds_dB = components_at_export_points()[1]
    print("  the same with gases and clouds exceeded in 1 % of the year:")
    print(f"  gases {np.abs(gases_dB - export.Ag_dB).max():.2g} dB", end="")
    print(f", clouds {np.abs(clouds_dB - export.Ac_dB).max():.2g} dB")
    recombined_dB = export.Ag_dB + np.hypot(export.Ac_dB + export.Ar_dB, export.As_dB)
    excess_dB = (recombined_dB - export.At_dB).max()
    print(f"  R2026b's components added up exceed its total by up to {excess_dB:.2f} dB")


def compare_with_aalborg_study() -> None:
    print("\nLargest difference, ITU-Rpy (previous editions) against the Aalborg study")
    with h5py.File(REPOSITORY_ROOT / "data/p618/aalborg_study.h5") as study, editions(*PREVIOUS_EDITIONS):
        elevation_deg = study["elevation_deg"][()]
        latitude_deg, longitude_deg = (np.full(elevation_deg.shape, value) for value in AALBORG_deg)
        for index, frequency_Hz in enumerate(study["frequency_Hz"]):
            losses_dB = attenuation_components_dB(
                latitude_deg, longitude_deg, frequency_Hz, elevation_deg, 1.0
            )
            sky_K = sky_noise_temperature_K(losses_dB[:3].sum(axis=0))
            loss_difference = np.abs(losses_dB[4] - study["attenuation_dB"][:, index]).max()
            sky_difference = np.abs(sky_K - study["sky_temperature_K"][:, index]).max()
            print(f"  {frequency_Hz / 1e9:g} GHz: {loss_difference:.2g} dB, {sky_difference:.2g} K")


def compare_with_arctic_tables() -> None:
    for name in ("arctic_13.5GHz.h5", "arctic_20.0GHz.h5"):
        table = load_table(REPOSITORY_ROOT / "data/p618" / name)
        latitude_deg, longitude_deg = np.meshgrid(table.latitude_deg, table.longitude_deg, indexing="ij")
        totals_dB = {}
        for label, chosen in (("previous", PREVIOUS_EDITIONS), ("current", CURRENT_EDITIONS)):
            with editions(*chosen):
                by_elevation = [
                    attenuation_components_dB(latitude_deg, longitude_deg, table.frequency_Hz, elevation, 1.0)
                    for elevation in table.elevation_deg
                ]
            totals_dB[label] = np.stack(by_elevation, axis=-1)[4]

        difference = np.abs(totals_dB["previous"] - table.attenuation_dB)
        print(f"\n{name}: ITU-Rpy (previous editions) differs by at most {difference.max():.2g} dB")
        print(f"  {np.mean(difference < 1e-4):.1%} of the {difference.size} points agree to 1e-4 dB")
        print(
            "  elevation, mean of the table, mean with current editions, smallest and largest table - current"
        )
        for index, elevation in enumerate(table.elevation_deg):
            old, new = table.attenuation_dB[..., index], totals_dB["current"][..., index]
            print(f"  {elevation:4.0f} {old.mean():6.2f} {new.mean():6.2f}", end="")
            print(f" {(old - new).min():6.2f} {(old - new).max():6.2f}")


def print_totals_per_site() -> None:
    export = load_matlab_reference("p618")
    iturpy_dB = components_at_export_points()
    with editions(*PREVIOUS_EDITIONS):
        previous_dB = components_at_export_points()
    elevation = 1  # 20 degrees
    print("\nTotal loss at 20 degrees elevation, 1 %: previous editions, R2026b, ITU-Rpy")
    for index, frequency_Hz in enumerate(export.frequencies_Hz):
        print(f"  {frequency_Hz / 1e9:g} GHz")
        for site, name in enumerate(SITES):
            at_point = (site, index, elevation)
            print(f"    {name:13s} {previous_dB[4][at_point]:.3f} {export.At_dB[at_point]:.3f}", end="")
            print(f" {iturpy_dB[4][at_point]:.3f}")


def print_steps_from_old_to_new() -> None:
    steps = (
        ("previous editions", PREVIOUS_EDITIONS),
        ("P.840-9 for clouds", (13, 12, 9)),
        ("P.676-13 for gases", (13, 13, 9)),
        ("P.618-14", CURRENT_EDITIONS),
    )
    for frequency_Hz in (12e9, 20e9):
        print(f"\nAalborg, {frequency_Hz / 1e9:g} GHz, 20 degrees, 1 %: {', '.join(COMPONENTS)}")
        for label, chosen in steps:
            with editions(*chosen):
                losses_dB = attenuation_components_dB(*map(np.array, AALBORG_deg), frequency_Hz, 20.0, 1.0)
            print(f"  {label:20s} {losses_dB}")


if __name__ == "__main__":
    main()

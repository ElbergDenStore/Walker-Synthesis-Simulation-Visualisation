"""The stored sweeps against the separate exact search behind docs/certificate.md."""

import csv
from collections import defaultdict
from pathlib import Path

import pytest

from walkersim.exact_coverage.exact_check import check_exactly
from walkersim.synthesis.candidates import CANDIDATE_DTYPE
from walkersim.synthesis.exact_evaluation import design_of, zone_of
from walkersim.synthesis.sweep_files import read_sweep

DATA = Path(__file__).parents[2] / "data"
KINDS = [("regional_delta", "delta"), ("star", "star")]


def rows_of(name: str) -> list[dict[str, str]]:
    with open(DATA / "certificate" / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


@pytest.mark.parametrize(("sweep_name", "kind"), KINDS)
def test_every_orbit_height_has_the_proven_size_and_all_designs_of_that_size(
    sweep_name: str, kind: str
) -> None:
    altitudes = read_sweep(DATA / "sweeps" / sweep_name).altitudes
    counts = {
        float(row["orbit_height_km"]): (int(row["smallest_num_sats"]), int(row["num_covering"]))
        for row in rows_of(f"exact_{kind}_earth_axis.csv")
    }
    assert len(counts) == 71
    assert counts == {a.orbit_height_km: (a.selected.num_sats, len(a.passing)) for a in altitudes}

    margins_deg = defaultdict(dict)
    for row in rows_of(f"exact_{kind}_earth_axis_designs.csv"):
        design = (int(row["num_planes"]), float(row["phasing"]), row["inclination_deg"])
        margins_deg[float(row["orbit_height_km"])][design] = float(row["lowest_margin_deg"])
    for altitude in altitudes:
        found = {
            (d.num_planes, d.phasing, f"{d.inclination_deg:.6f}"): d.margin_deg for d in altitude.passing
        }
        # The certificate stops 0.001 degrees above the lowest margin at most, the sweep 0.0001 below it.
        assert found == pytest.approx(margins_deg[altitude.orbit_height_km], abs=1.2e-3)


@pytest.mark.parametrize(("sweep_name", "kind"), KINDS)
def test_no_stored_design_has_a_gap(sweep_name: str, kind: str) -> None:
    """Checked again here for the design shown at each height; the others are in the test above."""
    stored = read_sweep(DATA / "sweeps" / sweep_name)
    for altitude in stored.altitudes:
        assert all(design.margin_deg >= 0 for design in altitude.passing)
        shown = altitude.selected
        values = tuple(getattr(shown, name) for name in CANDIDATE_DTYPE.names)
        candidate = dict(zip(CANDIDATE_DTYPE.names, values, strict=True))
        design = design_of(stored.config, altitude.orbit_height_km * 1e3, candidate)
        verdict = check_exactly(design, zone_of(stored.config))
        assert verdict.is_covered
        assert verdict.lowest_margin_deg == pytest.approx(shown.margin_deg, abs=1.2e-3)

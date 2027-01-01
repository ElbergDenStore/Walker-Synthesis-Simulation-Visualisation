"""`walkersim synthesize designs` for a search that tried several distances between the planes of a Star."""

from dataclasses import replace
from pathlib import Path

import pytest

from walkersim.config import EvenlySpaced, load_config, load_preset
from walkersim.plotting import stated_search
from walkersim.synthesis.candidates import design_of, zone_of
from walkersim.synthesis.exact_gap import constellation_of_design
from walkersim.synthesis.sweep import sweep

STARS = replace(
    load_preset("star"),
    orbit_heights_km=(1200.0,),
    num_planes_range=(3, 4),
    sats_per_plane_range=(10, 14),
    target_num_candidates=1,
    inclination_deg=EvenlySpaced(first=90, last=90, count=1),
    seam_ratio=EvenlySpaced(first=0.5, last=1, count=17),
)


@pytest.mark.parametrize(
    "how", [{"verification": "exact"}, {"verification": "sampled", "propagator": "sgp4"}]
)
def test_a_star_is_stated_with_the_distance_that_the_search_found(
    tmp_path: Path, how: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    config = replace(STARS, **how)
    (altitude,) = sweep(config, tmp_path, num_threads=1).altitudes
    found = design_of(config, 1200e3, vars(altitude.selected))
    assert stated_search.main([str(tmp_path)]) == 0
    assert " degrees apart" in capsys.readouterr().out

    (stated,) = stated_search.read_stated_designs(tmp_path)
    assert stated.plane_spacing_deg == found.plane_spacing_deg
    simulation = load_config(tmp_path / "smallest_design.toml")
    assert simulation.constellation == constellation_of_design(found, zone_of(config))
    assert simulation.propagator == config.propagator

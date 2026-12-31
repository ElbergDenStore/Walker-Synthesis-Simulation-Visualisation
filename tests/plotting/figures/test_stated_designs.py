"""A design that a table or a figure states covers exactly as it is stated, or is marked as one with gaps.

The numbers are read back from the written LaTeX, with nothing from the code that wrote it, and decided by the
exact check. A reader who types them in gets a constellation without gaps.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from matplotlib.figure import Figure

from tests.exact_coverage.test_exact_check import equatorial_zone
from walkersim.certification.exact_search import read_rows
from walkersim.exact_coverage.exact_check import Design, ZoneRequirement, check_exactly, find_gap
from walkersim.plotting.figures import FIGURES, delta_vs_star, elevation_limits, global_constellations
from walkersim.plotting.figures.constellation_views import view_config
from walkersim.plotting.figures.run_titles import geometry_parameters
from walkersim.plotting.figures.stored_sweeps import DELTA_SWEEP, PAPER_SWEEP, read_deltas
from walkersim.plotting.stated_design import as_printed
from walkersim.synthesis.analytical import design_walker_star
from walkersim.synthesis.smallest.layouts import STAR_FAMILIES, star_to_check

GAP_MARK = r"$^\dagger$"
ANGLE = r"(\d+)\\textdegree\{\}(?:(\d\d)\$'\$)?"
"""An angle in degrees, or in degrees and minutes."""


@dataclass(frozen=True)
class Stated:
    """A design as a reader sees it."""

    design: Design
    zone: ZoneRequirement
    is_marked: bool

    def assert_is_as_stated(self) -> None:
        """Check that it covers, unless the table says that it does not."""
        verdict = check_exactly(self.design, self.zone)
        assert verdict.is_covered != self.is_marked, f"{self}: margin {verdict.lowest_margin_deg:.4f} degrees"


def written_table(paths: list[Path]) -> tuple[str, list[list[str]]]:
    """Return the caption of a table, and its rows of numbers as cells."""
    text = paths[0].read_text(encoding="utf-8")
    caption = re.search(r"\\caption\{(.*)\}\n", text)[1]
    rows = [line.strip().removesuffix(r" \\").split(" & ") for line in text.splitlines()]
    return caption, [row for row in rows if len(row) > 1 and row[0].isdigit()]


def angles_deg(text: str) -> list[float]:
    """Return every angle in a piece of LaTeX, in degrees."""
    return [int(degrees) + int(minutes or 0) / 60 for degrees, minutes in re.findall(ANGLE, text)]


def min_elevation_deg(caption: str) -> float:
    (elevation_deg,) = angles_deg(re.search(r"minimum elevation (\S+)", caption)[1])
    return elevation_deg


def global_designs(output_dir: Path, designs: global_constellations.DesignSet) -> list[Stated]:
    """Return the four constellations per height of Table 5: Star, Delta, and the two shells."""
    paths = global_constellations.make(output_dir, designs)
    caption, rows = written_table(paths)
    header = re.search(r"\\textbf\{Alt.*", paths[0].read_text(encoding="utf-8"))[0]
    low_band_deg, high_band_deg = (tuple(angles_deg(cell)) for cell in header.split("&")[-2:])
    bands_deg = [(0.0, 90.0), (0.0, 90.0), low_band_deg, high_band_deg]

    stated = []
    for height_km, star, delta, composite, low, high in rows:
        sizes = []
        for kind, cell, band_deg in zip(
            ("star", "delta", "delta", "delta"), (star, delta, low, high), bands_deg, strict=True
        ):
            numbers = re.match(r"(\d+)/(\d+)/([\d.]+) ([\d.]+)\\textdegree\{\}", cell)
            assert numbers, f"{cell!r} does not state satellites, planes, phasing and inclination"
            num_sats, num_planes = int(numbers[1]), int(numbers[2])
            assert num_sats % num_planes == 0
            design = Design(
                kind,
                float(height_km) * 1e3,
                float(numbers[4]),
                num_planes,
                num_sats // num_planes,
                float(numbers[3]),
            )
            zone = ZoneRequirement(band_deg, min_elevation_deg(caption))
            stated.append(Stated(design, zone, GAP_MARK in cell))
            sizes.append(num_sats)
        assert int(composite) == sizes[2] + sizes[3]
    return stated


def compared_designs(output_dir: Path, sweep: Path) -> list[Stated]:
    """Return the Star and the Delta per height of Table 4."""
    caption, rows = written_table(delta_vs_star.make_table(output_dir, sweep))
    zone = ZoneRequirement(tuple(angles_deg(caption)[:2]), min_elevation_deg(caption))
    stated = []
    for row in rows:
        is_marked = [cell.endswith(GAP_MARK) for cell in (row[4], row[9])]
        height, *numbers = [float(cell.removesuffix(GAP_MARK)) for cell in row[:10]]
        star_sats, star_planes, star_per_plane, star_inclination = numbers[:4]
        delta_sats, delta_planes, delta_per_plane, phasing, delta_inclination = numbers[4:]
        assert star_sats == star_planes * star_per_plane and delta_sats == delta_planes * delta_per_plane
        half = star_planes / 2
        star = Design("star", height * 1e3, star_inclination, int(star_planes), int(star_per_plane), half)
        delta = Design(
            "delta", height * 1e3, delta_inclination, int(delta_planes), int(delta_per_plane), phasing
        )
        stated += [Stated(star, zone, is_marked[0]), Stated(delta, zone, is_marked[1])]
    return stated


@pytest.mark.parametrize(("designs", "num_with_gaps"), [("corrected", 0), ("any-planes", 0), ("paper", 7)])
def test_the_global_constellations_cover_as_printed(
    designs: global_constellations.DesignSet, num_with_gaps: int, tmp_path: Path
) -> None:
    stated = global_designs(tmp_path, designs)
    assert len(stated) == 16
    for one in stated:
        one.assert_is_as_stated()
    assert sum(one.is_marked for one in stated) == num_with_gaps


@pytest.mark.parametrize(("sweep", "num_with_gaps"), [(DELTA_SWEEP, 0), (PAPER_SWEEP, 2)])
def test_the_compared_constellations_cover_as_printed(
    sweep: Path, num_with_gaps: int, tmp_path: Path
) -> None:
    stated = compared_designs(tmp_path, sweep)
    assert len(stated) == 8
    for one in stated:
        one.assert_is_as_stated()
    assert sum(one.is_marked for one in stated) == num_with_gaps


def test_the_counts_for_other_elevation_limits_belong_to_stored_designs_that_cover(tmp_path: Path) -> None:
    """This table states sizes only. The designs are in the files that its header names."""
    (path,) = elevation_limits.make_table(tmp_path)
    rows = re.findall(
        r"^ +(.*?) *& (\d+) & (\d+) & (\d+) & \S+ & (\d+) & ", path.read_text(encoding="utf-8"), re.MULTILINE
    )
    assert len(rows) == 12
    limit_deg = 0
    for limit, height_km, star, in_ranges, any_delta in rows:
        limit_deg = int(angles_deg(limit)[0]) if limit else limit_deg
        zone = ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), float(limit_deg))
        families = {"smallest_star": star, "delta_in_ranges": in_ranges, "every_delta": any_delta}
        for family, num_sats in families.items():
            (stored,) = (
                row
                for row in read_rows(elevation_limits.RESULTS / f"{family}_{limit_deg}deg.csv")
                if row["orbit_height_km"] == height_km
            )
            assert stored["smallest_num_sats"] == num_sats
            planes, sats = int(stored["best_num_planes"]), int(stored["best_sats_per_plane"])
            height_m = float(height_km) * 1e3
            if family == "smallest_star":
                star_angles_deg = (float(stored["best_plane_spacing_deg"]), 180 / sats, 90)
                design = STAR_FAMILIES["half-stagger"].layout(planes, sats).at(height_m, star_angles_deg)
            else:
                inclination_deg = float(stored["best_inclination_deg"])
                design = Design(
                    "delta", height_m, inclination_deg, planes, sats, float(stored["best_phasing"])
                )
            assert planes * sats == int(num_sats)
            assert find_gap(design, zone).is_covered


def test_the_titles_of_figures_state_the_inclination_as_the_results_store_it() -> None:
    for delta in read_deltas(DELTA_SWEEP):
        config = view_config("delta", delta.orbit_height_km)
        stated_deg = float(geometry_parameters(config)["inclination"].removesuffix("°"))
        assert stated_deg == delta.inclination_deg


def test_a_design_gets_the_decimals_that_it_needs() -> None:
    high_latitudes = ZoneRequirement((54 + 35 / 60, 90), 20)

    def inclination(design: Design, zone: ZoneRequirement) -> str:
        return as_printed(design, zone).inclination

    # Covers from 80.8194 to 80.8237 degrees only.
    assert inclination(Design("delta", 500e3, 80.821253, 22, 8, 15), high_latitudes) == "80.82"
    # Has a gap at 76.98 degrees.
    region = ZoneRequirement((54 + 35 / 60, 83 + 40 / 60), 30)
    assert inclination(Design("delta", 770e3, 76.983044, 19, 9, 11), region) == "76.983"
    # Covers at 79 degrees too, but there it has less margin.
    assert inclination(Design("delta", 700e3, 78.866890, 20, 5, 14), high_latitudes) == "78.87"
    assert inclination(Design("delta", 700e3, 79, 20, 5, 14), high_latitudes) == "79"


def test_a_design_with_a_gap_is_marked() -> None:
    published = as_printed(Design("delta", 1000e3, 77, 13, 13, 5), ZoneRequirement((0, 90), 20))
    assert published.mark == GAP_MARK
    assert "HAS A GAP" in published.record


def test_a_design_that_is_undecided_is_not_stated() -> None:
    """One plane above the equator: its lowest margin is 0 along a whole curve of places and times."""
    undecided = Design("delta", 8000e3, 0, 1, 6, 0)
    zone = equatorial_zone(1e-6)
    assert find_gap(undecided, zone).is_undecided
    with pytest.raises(ValueError, match="cannot decide whether it covers"):
        as_printed(undecided, zone)


def test_the_plane_spacing_of_a_star_is_recorded_in_full() -> None:
    star = star_to_check(design_walker_star(1000e3, 54 + 35 / 60, 20))
    record = as_printed(star, ZoneRequirement((54 + 35 / 60, 90), 20)).record
    assert float(re.search(r"planes (\S+) degrees apart", record)[1]) == star.plane_spacing_deg


@pytest.mark.parametrize(
    "name", ["delta-vs-star", "delta-inclination", "star-validation", "gridsearch-planes"]
)
def test_a_title_states_the_region_itself(name: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    titles = []

    def record_title(figure: Figure, path: Path, **_: object) -> Path:
        titles.append(figure.axes[0].get_title())
        return path

    module = FIGURES[name].module()
    monkeypatch.setattr(module, "save_figure", record_title)
    FIGURES[name].make_function()(tmp_path)
    assert "Latitude: 54°35' to 83°40'" in titles[0]

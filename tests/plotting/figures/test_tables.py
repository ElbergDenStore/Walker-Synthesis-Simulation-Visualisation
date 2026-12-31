"""The generated tables agree with the numbers typed into the paper."""

import re
from dataclasses import replace
from pathlib import Path

import pytest

from tests.synthesis.test_sweep import SMALL_SWEEP
from walkersim.config import EvenlySpaced, load_preset
from walkersim.geometry.plane_spacing import PlaneSpacingRule
from walkersim.plotting.figures import (
    delta_vs_star,
    filter_performance_table,
    global_constellations,
    settings_tables,
)
from walkersim.plotting.figures.designs import design_at
from walkersim.plotting.figures.stored_sweeps import DELTA_SWEEP, PAPER_SWEEP, read_deltas
from walkersim.plotting.stated_design import GAP_MARK
from walkersim.synthesis.sweep import sweep
from walkersim.synthesis.sweep_files import FilterPerformance, StageCount

# Copied from the paper's main.tex.
PAPER_SEARCH_SPACE = r"""
        Orbital Altitude                & 500\text{--}1200\,km (10\,km steps) \\
        Number of orbital planes        & $2\text{--}25$ \\
        Satellites per plane            & $2\text{--}25$ \\
        Inclination                     & $70^{\circ}$ to $80^{\circ}$ (111 steps, $0.0909^{\circ}$) \\
        Phasing factor                  & $0$ to $(P-1)$ \\
"""
PAPER_FILTER_STAGES = r"""
        1 & 3 & 200 & $3.27 \times 10^3$ \\
        2 & 50 & 800 & $2.18 \times 10^5$ \\
        3 & 393 & $2.15 \times 10^3$ & $4.61 \times 10^6$ \\
"""
PAPER_WALKER_COMPARISON = r"""
    500 & 168 & 8 & 21 & 90 & 161 & 23 & 7 & 16 & 77.27 & 7 & 4.2\% \\
    700 & 102 & 6 & 17 & 90 & 96 & 12 & 8 & 7 & 76.09 & 6 & 5.9\% \\
    1000 & 65 & 5 & 13 & 90 & 56 & 4 & 14 & 2 & 76.91 & 9 & 13.8\% \\
    1200 & 52 & 4 & 13 & 90 & 42 & 7 & 6 & 2 & 71.73 & 10 & 19.2\% \\
"""
PAPER_FILTER_PERFORMANCE = r"""
        Full grid                        & 61,282,656 & --     & --    \\
        Reduced grid$^{\mathrm{a}}$      & 50,265,462 & 82.0\% & --    \\
        Simulated, stage 1                & 807,391    & 1.6\%  & 0.014 \\
        Simulated, stage 2                & 6,587      & 0.8\%  & 0.80  \\
        Simulated, stage 3                & 1,974      & 30.0\% & 12.0  \\
"""
PAPER_GLOBAL_CONSTELLATIONS = r"""
    500 & 299/13 90\textdegree{} & 500/25 79\textdegree{} & 507 & 300/25 49\textdegree{} & 207/23 80\textdegree{} \\
    700 & 180/10 90\textdegree{} & 285/15 77\textdegree{} & 268 & 168/21 48\textdegree{} & 100/20 79\textdegree{} \\
    1000 & 112/8 \,\, 90\textdegree{} & 169/13 77\textdegree{} & 160 & 104/13 47\textdegree{} & 56/4\,\,\,\,   77\textdegree{} \\
    1200 & 84/7 \,\,\,\,\, 90\textdegree{} & 132/11 75\textdegree{} & 128 & 80/10\,\,\,\,45\textdegree{} & 48/4 \,\,\,\,  78\textdegree{} \\
"""  # noqa: E501


def cells(rows: str) -> list[list[str]]:
    """Split table rows into cells, without the spaces and thin spaces that only align the columns."""
    return [
        [re.sub(r"\\,|\s", "", cell) for cell in line.removesuffix(r"\\").split("&")]
        for line in rows.strip().splitlines()
    ]


def test_search_space() -> None:
    assert cells(settings_tables.search_space_rows(load_preset("regional_delta"))) == cells(
        PAPER_SEARCH_SPACE
    )


def test_filter_stages() -> None:
    config = load_preset("regional_delta")
    assert cells(settings_tables.filter_stage_rows(config)) == cells(PAPER_FILTER_STAGES)


def walker_comparison_cells(sweep: Path, plane_spacing: PlaneSpacingRule) -> list[list[str]]:
    deltas = [design_at(read_deltas(sweep), height_km) for height_km in (500, 700, 1000, 1200)]
    rows = delta_vs_star.compare(deltas, plane_spacing)
    return cells("\n".join(map(delta_vs_star.table_row, rows)).replace(GAP_MARK, ""))


def test_walker_comparison_of_the_paper_s_sweep() -> None:
    assert walker_comparison_cells(PAPER_SWEEP, "linearised") == cells(PAPER_WALKER_COMPARISON)


def test_walker_comparison_of_this_program_has_another_delta_at_700_km_and_other_inclinations() -> None:
    computed, paper = walker_comparison_cells(DELTA_SWEEP, "linearised"), cells(PAPER_WALKER_COMPARISON)
    heights = [row[0] for row in computed]
    assert heights == ["500", "700", "1000", "1200"]
    delta_columns = slice(5, 10)  # satellites, planes, satellites per plane, phasing, inclination
    assert [row[delta_columns] for row in computed] == [
        ["161", "23", "7", "16", "77.45"],
        ["100", "20", "5", "14", "78.82"],
        ["56", "4", "14", "2", "76.91"],
        ["42", "7", "6", "2", "72.55"],
    ]
    inclination = 9
    for number in (0, 2, 3):
        del computed[number][inclination], paper[number][inclination]
        assert computed[number] == paper[number]


def test_the_exact_plane_spacing_makes_the_star_smaller_at_1000_and_1200_km() -> None:
    star_sizes = [row[1:4] for row in walker_comparison_cells(DELTA_SWEEP, "ellipsoidal")]
    assert star_sizes == [["168", "8", "21"], ["102", "6", "17"], ["64", "4", "16"], ["48", "4", "12"]]


def test_filter_performance_has_the_rows_of_the_paper() -> None:
    """The paper's counts, given as a result, become the paper's rows, except that 12.0 s loses a digit."""
    stages = [("1", 807_391, 0.014), ("2", 6_587, 0.80), ("3", 1_974, 12.0)]
    performance = FilterPerformance(
        num_altitudes=71,
        full_grid_size=61_282_656,
        reduced_grid_size=50_265_462,
        stages=tuple(StageCount(name, entered, 0, 0, entered * time_s) for name, entered, time_s in stages),
        wall_time_s=0.99 * 3600,
        num_valid_designs=1135,
    )
    paper = cells(PAPER_FILTER_PERFORMANCE)
    assert paper[-1].pop() == "12.0"
    paper[-1].append("12")
    assert cells(filter_performance_table.table_rows(performance, shows_samples=False)) == paper


def test_filter_performance_of_an_exact_search_says_what_was_decided(tmp_path: Path) -> None:
    (path,) = filter_performance_table.make(tmp_path)
    table = path.read_text(encoding="utf-8")
    assert "margin is proven" in table and "NUM_" not in table and "WALL_" not in table
    counts = {
        name: int(re.search(rf"{name} & ([\d,]+)", table)[1].replace(",", ""))
        for name in ("Decided exactly", "Rejected at a gap", "Proven to cover")
    }
    assert counts["Decided exactly"] == counts["Rejected at a gap"] + counts["Proven to cover"]


def test_filter_performance_shows_the_samples_of_a_search_that_stops_at_gaps(tmp_path: Path) -> None:
    config = replace(SMALL_SWEEP, orbit_heights_km=EvenlySpaced(first=1200, last=1200, count=1))
    sweep(config, tmp_path / "sweep")
    (path,) = filter_performance_table.make(tmp_path, tmp_path / "sweep")
    table = path.read_text(encoding="utf-8")
    assert r"\textbf{Avg.\ Samples}" in table and "from 3 start times" in table
    rows = [line for line in table.splitlines() if "Simulated, stage" in line]
    assert [row.count("&") for row in rows] == [4, 4, 4]


def test_filter_performance_of_a_search_with_thresholds_has_the_layout_of_the_paper(tmp_path: Path) -> None:
    config = replace(
        SMALL_SWEEP,
        orbit_heights_km=EvenlySpaced(first=1200, last=1200, count=1),
        fast=replace(SMALL_SWEEP.fast, min_coverage_pct=99.9),
    )
    sweep(config, tmp_path / "sweep")
    (path,) = filter_performance_table.make(tmp_path, tmp_path / "sweep")
    table = path.read_text(encoding="utf-8")
    assert "Samples" not in table and "NUM_" not in table and r"\multicolumn{4}" in table


def test_filter_performance_needs_a_sweep_folder(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="not the folder of a sweep"):
        filter_performance_table.make(tmp_path, tmp_path)


def test_the_published_global_constellations_equal_the_paper() -> None:
    """The table has the phasing and more decimals than the paper, and marks the designs with gaps."""

    def as_the_paper_prints_it(cell: str) -> str:
        design = re.match(r"(\d+/\d+)/[\d.]+?(\d\d(?:\.\d\d)?)\\textdegree", cell)
        return rf"{design[1]}{float(design[2]):.0f}\textdegree{{}}" if design else cell

    rows = [
        global_constellations.table_row(global_constellations.global_constellations(height_km, "paper"))
        for height_km in global_constellations.HEIGHTS_KM
    ]
    with_two_digits = [[as_the_paper_prints_it(cell) for cell in row] for row in cells("\n".join(rows))]
    assert with_two_digits == cells(PAPER_GLOBAL_CONSTELLATIONS)

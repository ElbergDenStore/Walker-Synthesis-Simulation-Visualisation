"""The generated tables agree with the numbers typed into the paper."""

import re

from walkersim.config import load_preset
from walkersim.plotting.figures import delta_vs_star, global_constellations, settings_tables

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


def test_walker_comparison() -> None:
    deltas = delta_vs_star.read_designs(delta_vs_star.PAPER_SWEEP, "walker_delta")
    rows = delta_vs_star.compare(
        [delta_vs_star.design_at(deltas, height_km) for height_km in delta_vs_star.TABLE_HEIGHTS_KM]
    )
    assert cells("\n".join(map(delta_vs_star.table_row, rows))) == cells(PAPER_WALKER_COMPARISON)


def test_global_constellations() -> None:
    rows = map(global_constellations.table_row, global_constellations.HEIGHTS_KM)
    assert cells("\n".join(rows)) == cells(PAPER_GLOBAL_CONSTELLATIONS)

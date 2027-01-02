from matplotlib import pyplot as plt

from walkersim.orbit_history.csv_table import read_rows
from walkersim.plotting.figures import regional_ellipses
from walkersim.plotting.figures.lingering_orbits import TABLES


def test_the_bars_end_where_the_numbers_are() -> None:
    """A line of matplotlib sticks out by half its width at both ends if nobody says otherwise."""
    figure = regional_ellipses.draw_against_walker()
    left = figure.axes[0]
    (first, *_) = [line for line in left.lines if line.get_label() == "Walker, 1200 to 550 km"]
    plt.close(figure)
    numbers = [
        int(row["at_least"])
        for row in read_rows(TABLES / "walker.csv")
        if (row["region"], row["min_elevation_deg"]) == ("Greenland", "20.0")
    ]
    assert list(first.get_xdata()) == [min(numbers), max(numbers)]
    assert {line.get_solid_capstyle() for line in left.lines if line.get_linewidth() == 6} == {"butt"}

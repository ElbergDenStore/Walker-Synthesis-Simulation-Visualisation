import numpy as np
import pytest
from matplotlib import pyplot as plt

from walkersim.exact_coverage.ellipse_check import lowest_elevation
from walkersim.plotting.figures import lingering_orbits
from walkersim.synthesis.regional_ellipses.cost import satellites_that_serve
from walkersim.synthesis.regional_ellipses.tables import constellation_of, region_of


def test_a_line_is_broken_where_it_is_not_drawn_and_where_the_longitude_jumps() -> None:
    longitude_deg = np.array([170.0, 175, 179, -178, -170, -160, -150])
    is_drawn = np.array([True, True, True, True, True, False, True])
    pieces = lingering_orbits._pieces(longitude_deg, is_drawn)
    assert [piece.tolist() for piece in pieces] == [[0, 1, 2], [3, 4]]


def test_only_short_steps_over_180_degrees_are_joined_again() -> None:
    """The second jump is a step over a pole, which would draw a line across the map."""
    longitude_deg = np.array([170.0, 179.9, -179.9, -90.2, 90.1, 80.0])
    assert lingering_orbits._steps_over_180(longitude_deg).tolist() == [False, True, False, False, False]


def test_of_the_stored_design_that_a_figure_shows_some_satellite_always_serves() -> None:
    row = lingering_orbits.stored_row("24 h, still apogee", "Greenland", 40.0)
    constellation, region = constellation_of(row), region_of(row)
    assert lowest_elevation(constellation, region).proven_deg >= 40
    serves = satellites_that_serve(constellation.positions_m(np.linspace(0, 6, 50)), region)
    assert serves.any(axis=1).all()


def test_a_case_without_a_constellation_is_refused() -> None:
    with pytest.raises(ValueError, match="no constellation"):
        lingering_orbits.stored_row("geostationary", "Greenland", 20.0)


def test_the_title_has_the_words_of_the_document_and_short_angles() -> None:
    row = lingering_orbits.stored_row("12 h, still apogee", "Greenland", 40.0)
    figure = lingering_orbits.draw(row)
    title = figure.get_suptitle()
    plt.close(figure)
    assert "12 h ellipse, apogee stays" in title and "Inclination: 63.43°" in title
    assert "Argument of Perigee: " in title

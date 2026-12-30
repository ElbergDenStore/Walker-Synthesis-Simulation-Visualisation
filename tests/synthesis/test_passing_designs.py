"""The rule that picks one of the designs that pass at an orbit height."""

from walkersim.synthesis.passing_designs import PassingDesign, representative_design


def designs(num_planes: int, phasing: float, *inclinations_deg: float) -> list[PassingDesign]:
    """Return designs of 48 satellites with the same architecture."""
    return [
        PassingDesign(num_planes, 48 // num_planes, 48, inclination_deg, phasing)
        for inclination_deg in inclinations_deg
    ]


def test_it_is_nearest_the_middle_of_the_band() -> None:
    passing = designs(4, 2, 70, 76, 76.5, 80)
    assert representative_design(passing) == passing[1]
    assert representative_design(passing[:1]) == passing[0]


def test_of_two_designs_equally_near_the_middle_it_is_the_lower_one() -> None:
    passing = designs(4, 2, 75, 75.1, 75.2, 75.3)
    assert representative_design(passing) == passing[1]


def test_it_has_the_fewest_planes_even_if_another_band_is_wider() -> None:
    few_planes, wide = designs(4, 2, 77, 77.1, 77.2), designs(8, 3, 70, 71, 72, 73, 74)
    assert representative_design(wide + few_planes) == few_planes[1]


def test_bands_are_not_joined_across_architectures() -> None:
    """The middle of all inclinations together would be 75, at the end of the narrow band."""
    narrow, wide = designs(4, 2, 74.9, 75), designs(4, 3, 76, 78, 80) + designs(8, 1, 70)
    assert representative_design(narrow + wide) == designs(4, 3, 78)[0]


def test_of_equally_few_planes_it_is_in_the_widest_band_then_the_fuller_one() -> None:
    many, wide = designs(4, 2, 77, 77.1, 77.2, 77.3), designs(4, 3, 70, 71, 72)
    assert representative_design(many + wide) == wide[1]
    sparse, full = designs(4, 2, 70.1, 70.3), designs(4, 3, 75.1, 75.2, 75.3)
    assert representative_design(sparse + full) == full[1]

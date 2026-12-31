"""The rule that picks one of the designs that pass at an orbit height."""

from dataclasses import replace

from walkersim.synthesis.passing_designs import PassingDesign, inclination_bands, representative_design


def band(num_planes: int, phasing: float, first_step: int, count: int) -> list[PassingDesign]:
    """Return designs of 48 satellites at neighbouring inclinations, from `70 + first_step / 10` degrees."""
    first_index = 10_000 * num_planes + 1000 * int(phasing)
    return [
        PassingDesign(first_index + step, num_planes, 48 // num_planes, 48, round(70 + step / 10, 1), phasing)
        for step in range(first_step, first_step + count)
    ]


def test_it_is_in_the_middle_of_the_band() -> None:
    assert representative_design(band(4, 2, 10, 5)).inclination_deg == 71.2
    assert representative_design(band(4, 2, 10, 1)).inclination_deg == 71.0


def test_of_two_in_the_middle_it_is_the_lower_one() -> None:
    assert representative_design(band(4, 2, 10, 4)).inclination_deg == 71.1


def test_it_has_the_fewest_planes_even_if_another_band_is_wider() -> None:
    few_planes, wide = band(4, 2, 70, 3), band(8, 3, 0, 40)
    assert representative_design(wide + few_planes) == few_planes[1]


def test_a_band_without_tolerance_is_passed_over_even_if_it_has_fewer_planes() -> None:
    """The case of 940 km: 4 x 16 passes at one inclination only, 8 x 8 at 43."""
    single, wide = band(4, 2, 70, 1), band(8, 3, 0, 43)
    assert representative_design(single + wide) == wide[21]
    assert representative_design(band(4, 2, 70, 2) + wide) == wide[21]


def test_without_any_tolerant_band_the_fewest_planes_count_again() -> None:
    assert representative_design(band(4, 2, 70, 1) + band(8, 3, 0, 2)) == band(4, 2, 70, 1)[0]


def test_a_failure_inside_ends_a_band() -> None:
    """The middle of all these inclinations together would be the one that failed."""
    lower, upper = band(4, 2, 0, 3), band(4, 2, 4, 4)
    assert inclination_bands(lower + upper) == [lower, upper]
    assert representative_design(lower + upper) == upper[1]


def test_architectures_have_bands_of_their_own() -> None:
    """Also if their places in the grid follow each other, as the end of one and the start of the next do."""
    end = PassingDesign(110, 4, 12, 48, 80.0, 1)
    start = PassingDesign(111, 4, 12, 48, 70.0, 2)
    assert inclination_bands([end, start]) == [[end], [start]]


def test_with_proven_margins_the_largest_one_counts_and_nothing_else() -> None:
    """The same designs without margins show the band of few planes."""
    few_planes, single = band(4, 2, 70, 5), band(8, 3, 0, 1)
    proven = [replace(design, margin_deg=0.1) for design in few_planes] + [replace(single[0], margin_deg=0.2)]
    assert representative_design(few_planes + single) == few_planes[2]
    assert representative_design(proven) == proven[-1]
